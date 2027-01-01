"""StudyBoard v2 + Local Knowledge Explorer HTTP daemon (:8765) with offline KaTeX, QR pairing, and attempt history."""
from __future__ import annotations

import hashlib
import hmac
import html
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .config import DIMENSIONS, board_data_dir, legacy_studyboard_dir, repo_root, studyboard_port
from .db import connect
from .fsrs_fire import build_daily_queue
from .graph import academic_discovery, best_mastery_at_or_above, compare_benchmark, compute_outer_fringe, sync_graph_to_db
from .rasterize import cluster_strokes, render_page_views, stroke_bbox

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATE_LOCK = threading.Lock()
SUBMIT_COND = threading.Condition(STATE_LOCK)

GRID_CELL_RE = re.compile(r"^([A-Ha-h])([1-8])(?::([A-Ha-h])([1-8]))?$")
MAX_TUTOR_FEED = 40
VALID_FEED_KINDS = frozenset(
    {"problem", "feedback", "clarify", "verified", "derivation", "question", "hint", "note"}
)


def get_or_create_token() -> str:
    leg = legacy_studyboard_dir() / ".token"
    if leg.exists() and leg.read_text(encoding="utf-8").strip():
        return leg.read_text(encoding="utf-8").strip()
    tok = secrets.token_urlsafe(12)
    fd = os.open(str(leg), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(tok + "\n")
    return tok


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def board_url() -> str:
    tok = get_or_create_token()
    return f"http://{lan_ip()}:{studyboard_port()}/?t={tok}"


def explorer_url() -> str:
    tok = get_or_create_token()
    return f"http://127.0.0.1:{studyboard_port()}/explorer?t={tok}"


def generate_qr_svg(url: str) -> bytes:
    try:
        import segno

        qr = segno.make(url, error="m")
        buf = io.BytesIO()
        qr.save(buf, kind="svg", scale=5, border=2, xmldecl=False)
        return buf.getvalue()
    except Exception:
        safe_u = html.escape(url)
        fallback = f'<svg xmlns="http://www.w3.org/2000/svg" width="180" height="40"><text x="8" y="24" font-size="12">{safe_u}</text></svg>'
        return fallback.encode("utf-8")


def _active_dir() -> Path:
    d = board_data_dir() / "active"
    (d / "refs").mkdir(parents=True, exist_ok=True)
    return d


def _safe_slug(val: str, fallback: str = "scratch") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (val or "").strip()).strip("._")
    return cleaned or fallback


def _atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def load_doc() -> dict[str, Any]:
    f = _active_dir() / "strokes.json"
    if f.exists():
        try:
            loaded = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                return loaded
        except Exception:
            pass
    return {"rev": 0, "cur": 0, "problem_id": "scratch", "attempt_id": "att_init", "pages": [[]]}


def load_prompt_state() -> dict[str, Any]:
    f = _active_dir() / "prompt.json"
    if f.exists():
        try:
            loaded = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                feed = loaded.get("tutor_feed")
                if not isinstance(feed, list):
                    feed = []
                loaded["tutor_feed"] = feed
                last_seq = int(feed[-1].get("seq", 0)) if feed and isinstance(feed[-1], dict) else 0
                loaded["feed_seq"] = max(int(loaded.get("feed_seq") or 0), last_seq)
                return loaded
        except Exception:
            pass
    leg_p = legacy_studyboard_dir() / "prompt.txt"
    txt = leg_p.read_text(encoding="utf-8") if leg_p.exists() else ""
    return {
        "problem_id": "scratch",
        "attempt_id": "att_init",
        "mode_badge": "StudyBoard",
        "prompt_md": txt,
        "banner_md": "",
        "annotations": [],
        "references": [],
        "tutor_feed": [],
        "feed_seq": 0,
        "updated_at": time.time(),
    }


def _append_tutor_feed(
    prm: dict[str, Any],
    *,
    kind: str,
    title: str,
    problem_id: str,
    markdown_latex: str,
) -> None:
    md = markdown_latex.strip()
    if not md:
        return
    norm_kind = kind if kind in VALID_FEED_KINDS else "note"
    norm_title = (title or "Tutor").strip()[:120] or "Tutor"
    feed = [item for item in (prm.get("tutor_feed") or []) if isinstance(item, dict)]
    if feed:
        last = feed[-1]
        if (
            last.get("kind") == norm_kind
            and last.get("title") == norm_title
            and last.get("problem_id") == problem_id
            and last.get("markdown_latex") == md
        ):
            return
    last_seq = int(feed[-1].get("seq", 0)) if feed else 0
    next_seq = max(int(prm.get("feed_seq") or 0), last_seq) + 1
    feed.append(
        {
            "seq": next_seq,
            "ts": time.time(),
            "kind": norm_kind,
            "title": norm_title,
            "problem_id": problem_id,
            "markdown_latex": md,
        }
    )
    prm["feed_seq"] = next_seq
    prm["tutor_feed"] = feed[-MAX_TUTOR_FEED:]


def load_submit_state() -> dict[str, Any]:
    f = _active_dir() / "submit.json"
    if f.exists():
        try:
            loaded = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                return loaded
        except Exception:
            pass
    return {"seq": 0, "last": None}


def list_problem_attempts(problem_id: str) -> list[dict[str, Any]]:
    safe_pid = _safe_slug(problem_id)
    root = board_data_dir() / "attempts" / safe_pid
    if not root.is_dir():
        return []
    items = []
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        sf = d / "strokes.json"
        starred = (d / "starred.json").is_file()
        full_pngs = sorted(p.name for p in d.glob("page-*.full.png"))
        saved_at = sf.stat().st_mtime if sf.exists() else d.stat().st_mtime
        items.append(
            {
                "folder": f"{safe_pid}/{d.name}",
                "name": d.name,
                "saved_at": saved_at,
                "starred": starred,
                "pages": full_pngs,
            }
        )
    return items


def resolve_grid_or_cluster_bbox(strokes: list[dict[str, Any]], target: str) -> tuple[list[float] | None, str | None]:
    """Resolve either a cluster ID (`S3`) or an 8x8 margin grid coordinate (`B3` or `C2:F5`) to world coordinates."""
    clusters = cluster_strokes(strokes)
    matched = next((c for c in clusters if c["cluster_id"].upper() == target.upper()), None)
    if matched:
        return matched["world_bbox"], matched["cluster_id"]

    gm = GRID_CELL_RE.match(target.strip())
    if gm and strokes:
        bbs = [stroke_bbox(s) for s in strokes]
        valid = [b for b in bbs if b is not None]
        if valid:
            wx1 = min(b[0] for b in valid)
            wy1 = min(b[1] for b in valid)
            wx2 = max(wx1 + 120.0, max(b[2] for b in valid))
            wy2 = max(wy1 + 100.0, max(b[3] for b in valid))
            c1 = ord(gm.group(1).upper()) - ord("A")
            r1 = int(gm.group(2)) - 1
            c2 = (ord(gm.group(3).upper()) - ord("A")) if gm.group(3) else c1
            r2 = (int(gm.group(4)) - 1) if gm.group(4) else r1
            c_lo, c_hi = min(c1, c2), max(c1, c2)
            r_lo, r_hi = min(r1, r2), max(r1, r2)
            cw = (wx2 - wx1) / 8.0
            rh = (wy2 - wy1) / 8.0
            return [
                round(wx1 + c_lo * cw, 1),
                round(wy1 + r_lo * rh, 1),
                round(wx1 + (c_hi + 1) * cw, 1),
                round(wy1 + (r_hi + 1) * rh, 1),
            ], target.upper()
    return None, None


def _render_and_publish(doc: dict[str, Any], page_1based: int | None = None) -> dict[str, Any]:
    pages = doc.get("pages") or [[]]
    cur_idx = int(doc.get("cur") or 0)
    if page_1based is not None:
        cur_idx = max(0, min(len(pages) - 1, page_1based - 1))
    cur_idx = max(0, min(len(pages) - 1, cur_idx))
    strokes = pages[cur_idx]

    act = _active_dir()
    prefix = f"page-{cur_idx + 1:03d}"
    views = render_page_views(strokes, act, prefix=prefix)
    _atomic_json(act / f"{prefix}.clusters.json", views["clusters"])

    leg = legacy_studyboard_dir()
    try:
        shutil.copy2(views["full_png"], leg / "full.png")
        shutil.copy2(views["full_png"], leg / "latest.png")
        shutil.copy2(views["focus_png"], leg / "focus.png")
    except Exception:
        pass
    return views | {"page": cur_idx + 1, "total_pages": len(pages)}


_LAST_GRAPH_SIGNATURE: tuple[str, int, str] | None = None


def _graph_source_signature() -> tuple[str, int, str]:
    rroot = repo_root()
    files = [
        *sorted((rroot / "subjects").rglob("*.md")),
        *sorted((rroot / "curricula").rglob("*.yaml")),
        *sorted((rroot / "curricula").rglob("problems.md")),
    ]
    h = hashlib.sha256()
    count = 0
    for f in files:
        try:
            st = f.stat()
        except OSError:
            continue
        rel = f.relative_to(rroot).as_posix()
        h.update(f"{rel}\0{st.st_mtime_ns}\0{st.st_size}\n".encode("utf-8"))
        count += 1
    return (str(rroot), count, h.hexdigest())


def _contained_file(base: Path, rel: str) -> Path | None:
    """Resolve `rel` under `base` and return the file only if strictly contained inside `base`."""
    try:
        base_r = base.resolve()
        cand = (base_r / rel.lstrip("/\\")).resolve()
    except OSError:
        return None
    return cand if cand.is_relative_to(base_r) and cand.is_file() else None


def _explorer_payload(force_sync: bool = False) -> dict[str, Any]:
    global _LAST_GRAPH_SIGNATURE
    sig = _graph_source_signature()
    with connect() as con:
        n_existing = con.execute("SELECT COUNT(*) AS n FROM concepts").fetchone()["n"]
        if force_sync or n_existing == 0 or _LAST_GRAPH_SIGNATURE != sig:
            try:
                sync_graph_to_db(con)
                _LAST_GRAPH_SIGNATURE = sig
            except Exception:
                con.rollback()
                if n_existing == 0:
                    raise
        outer_ids = {f["concept_id"] for f in compute_outer_fringe(con)}
        now_str = time.strftime("%Y-%m-%dT%H:%M:%S")
        due_ids = {
            r["concept_id"]
            for r in con.execute("SELECT DISTINCT concept_id FROM fsrs_schedules WHERE due_at <= ?", (now_str,)).fetchall()
        }

        nodes = []
        for c in con.execute("SELECT * FROM concepts ORDER BY discipline, area, concept_id").fetchall():
            cid = c["concept_id"]
            lvl = c["default_level"]
            m, conf = best_mastery_at_or_above(con, cid, lvl)
            any_m, _ = best_mastery_at_or_above(con, cid, "survey")

            sm_rows = con.execute("SELECT * FROM student_mastery WHERE concept_id = ?", (cid,)).fetchall()
            mcs = con.execute(
                "SELECT misconception_id, description, status, occurrences FROM misconceptions WHERE concept_id = ?",
                (cid,),
            ).fetchall()
            evs = con.execute(
                "SELECT created_at, academic_level, old_mastery, new_mastery, rationale FROM evidence_log WHERE concept_id = ? ORDER BY created_at DESC LIMIT 6",
                (cid,),
            ).fetchall()

            if cid in due_ids:
                state = "due"
            elif m >= 4 and conf >= 0.6:
                state = "mastered"
            elif m >= 1 and conf >= 0.6:
                state = "active"
            elif any_m >= 3:
                state = "prior"
            elif cid in outer_ids:
                state = "fringe"
            else:
                state = "unexplored"

            dims_out = {}
            if sm_rows:
                best_row = max(sm_rows, key=lambda r: (r["current_mastery"], r["confidence"]))
                for d in DIMENSIONS:
                    if best_row[f"dim_{d}"] is not None:
                        dims_out[d] = best_row[f"dim_{d}"]

            nodes.append(
                {
                    "concept_id": cid,
                    "title": c["title"],
                    "discipline": c["discipline"],
                    "area": c["area"],
                    "default_level": lvl,
                    "mastery": m if m > 0 else any_m,
                    "confidence": conf,
                    "state": state,
                    "dimensions": dims_out,
                    "summary_md": c["summary_md"],
                    "misconceptions": [dict(x) for x in mcs],
                    "evidence": [dict(x) for x in evs],
                }
            )

        edges = [
            dict(e)
            for e in con.execute("SELECT source_id, target_id, rel_type, weight FROM concept_edges").fetchall()
        ]
        review_45 = build_daily_queue(con, available_minutes=45, sync_nextup=False)
        disc = academic_discovery(con, days=90)

        benchmarks = []
        bdir = repo_root() / "benchmarks"
        if bdir.is_dir():
            for bf in sorted(bdir.glob("*.yaml")):
                try:
                    benchmarks.append(compare_benchmark(con, bf.stem))
                except Exception:
                    pass

        sources = [
            dict(s)
            for s in con.execute(
                "SELECT source_id, title, authors, year, provenance_tier, has_text_layer, total_pdf_pages, page_offset FROM doc_sources"
            ).fetchall()
        ]

    return {
        "board_url": board_url(),
        "nodes": nodes,
        "edges": edges,
        "review_plan": review_45,
        "discovery": disc,
        "benchmarks": benchmarks,
        "sources": sources,
    }


class StudyBoardHandler(BaseHTTPRequestHandler):
    token: str = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        pass

    def _check_auth(self, query: dict[str, list[str]]) -> bool:
        if not self.token:
            return False
        hdr_b = self.headers.get("x-board-key", "").strip().encode("utf-8", errors="surrogatepass")
        qtok_b = (query.get("t") or [""])[0].strip().encode("utf-8", errors="surrogatepass")
        tok_b = self.token.encode("utf-8")
        return hmac.compare_digest(hdr_b, tok_b) or hmac.compare_digest(qtok_b, tok_b)

    def _send_bytes(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, code: int, obj: Any) -> None:
        self._send_bytes(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(
        self,
        max_bytes: int = 12 * 1024 * 1024,
        *,
        allow_empty: bool = False,
    ) -> dict[str, Any] | None:
        raw_hdr = self.headers.get("Content-Length")
        if raw_hdr is None or raw_hdr.strip() == "":
            return {} if allow_empty else None
        try:
            length = int(raw_hdr)
        except ValueError:
            return None
        if length == 0:
            return {} if allow_empty else None
        if length < 0 or length > max_bytes:
            return None
        raw = self.rfile.read(length)
        if not raw and allow_empty:
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        q = parse_qs(parsed.query)

        if path == "/api/health":
            return self._send_json(200, {"ok": True, "version": "2.2", "capabilities": ["tutor_feed"]})

        if path.startswith("/static/"):
            rel = path[len("/static/") :]
            candidate = _contained_file(STATIC_DIR, rel) or _contained_file(_active_dir() / "refs", rel)
            if candidate is None:
                return self._send_json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
            return self._send_bytes(200, candidate.read_bytes(), ctype)

        if not self._check_auth(q):
            return self._send_json(403, {"error": "forbidden: open with ?t=<token> from `learnings` or `studyboard-server`"})

        if path in ("/", "/index.html"):
            return self._send_bytes(200, (STATIC_DIR / "board.html").read_bytes(), "text/html; charset=utf-8")

        if path in ("/explorer", "/explorer/"):
            return self._send_bytes(200, (STATIC_DIR / "explorer.html").read_bytes(), "text/html; charset=utf-8")

        if path == "/api/qr.svg":
            return self._send_bytes(200, generate_qr_svg(board_url()), "image/svg+xml; charset=utf-8")

        if path == "/api/explorer":
            return self._send_json(200, _explorer_payload())

        if path == "/api/state":
            with STATE_LOCK:
                doc = load_doc()
                prm = load_prompt_state()
                sub = load_submit_state()
            return self._send_json(200, {"doc": doc, "prompt": prm, "submit": sub, "board_url": board_url()})

        if path == "/api/attempts":
            prob_id = (q.get("problem_id") or [load_doc().get("problem_id", "scratch")])[0]
            if ".." in Path(prob_id).parts:
                return self._send_json(400, {"error": "invalid problem_id"})
            return self._send_json(200, {"problem_id": prob_id, "attempts": list_problem_attempts(prob_id)})

        if path == "/api/attempt-png":
            folder = (q.get("folder") or [""])[0]
            fname = (q.get("file") or ["page-001.full.png"])[0]
            base_att = (board_data_dir() / "attempts").resolve()
            target = (base_att / folder / fname).resolve()
            if not str(target).startswith(str(base_att) + os.sep) or not target.is_file():
                return self._send_json(404, {"error": "attempt image not found"})
            return self._send_bytes(200, target.read_bytes(), "image/png")

        if path == "/api/snapshot":
            req_page = int((q.get("page") or ["0"])[0]) or None
            with STATE_LOCK:
                doc = load_doc()
                views = _render_and_publish(doc, page_1based=req_page)
            return self._send_json(200, views)

        if path == "/api/wait":
            since_seq = int((q.get("since") or ["0"])[0])
            timeout_s = min(3600.0, max(0.5, float((q.get("timeout") or ["30"])[0])))
            deadline = time.time() + timeout_s
            with SUBMIT_COND:
                while True:
                    sub = load_submit_state()
                    if int(sub.get("seq", 0)) > since_seq:
                        return self._send_json(200, {"submitted": True, "submit": sub})
                    rem = deadline - time.time()
                    if rem <= 0:
                        return self._send_json(200, {"submitted": False, "seq": sub.get("seq", 0)})
                    SUBMIT_COND.wait(timeout=min(rem, 5.0))

        return self._send_json(404, {"error": "not found"})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)
        if not self._check_auth(q):
            return self._send_json(403, {"error": "forbidden"})

        if parsed.path == "/api/strokes":
            body = self._read_json()
            if (
                not body
                or not isinstance(body.get("pages"), list)
                or not body["pages"]
                or not isinstance(body.get("problem_id"), str)
                or not isinstance(body.get("attempt_id"), str)
            ):
                return self._send_json(400, {"error": "invalid strokes payload (pages, problem_id, and attempt_id required)"})
            with STATE_LOCK:
                cur_doc = load_doc()
                cur_prob = cur_doc.get("problem_id", "scratch")
                cur_att = cur_doc.get("attempt_id", "att_init")
                if body["problem_id"] != cur_prob or body["attempt_id"] != cur_att:
                    return self._send_json(
                        409,
                        {
                            "error": "stale board document",
                            "current_problem_id": cur_prob,
                            "current_attempt_id": cur_att,
                        },
                    )
                new_rev = int(cur_doc.get("rev", 0)) + 1
                doc = {
                    "rev": new_rev,
                    "cur": max(0, min(len(body["pages"]) - 1, int(body.get("cur", 0)))),
                    "problem_id": cur_prob,
                    "attempt_id": cur_att,
                    "pages": body["pages"],
                    "saved_at": time.time(),
                }
                _atomic_json(_active_dir() / "strokes.json", doc)
                views = _render_and_publish(doc)
            return self._send_json(200, {"ok": True, "rev": new_rev, "cluster_count": len(views["clusters"])})

        if parsed.path == "/api/prompt":
            body = self._read_json()
            if not body:
                return self._send_json(400, {"error": "invalid prompt payload"})
            for str_key in ("problem_id", "attempt_id", "mode_badge", "prompt_md", "banner_md"):
                if str_key in body and not isinstance(body[str_key], str):
                    return self._send_json(400, {"error": f"invalid {str_key}"})
            if "references" in body and (
                not isinstance(body["references"], list)
                or not all(isinstance(x, dict) for x in body["references"])
            ):
                return self._send_json(400, {"error": "invalid references"})
            if "add_annotation" in body:
                if not isinstance(body["add_annotation"], dict):
                    return self._send_json(400, {"error": "invalid add_annotation"})
                if "page" in body["add_annotation"]:
                    try:
                        int(body["add_annotation"]["page"])
                    except (TypeError, ValueError):
                        return self._send_json(400, {"error": "invalid annotation page"})
            if "append_references" in body and (
                not isinstance(body["append_references"], list)
                or not all(isinstance(x, dict) for x in body["append_references"])
            ):
                return self._send_json(400, {"error": "invalid append_references"})
            if "add_tutor_message" in body:
                tmsg = body["add_tutor_message"]
                if (
                    not isinstance(tmsg, dict)
                    or not isinstance(tmsg.get("content_md"), str)
                    or not tmsg["content_md"].strip()
                ):
                    return self._send_json(400, {"error": "invalid add_tutor_message"})
            with STATE_LOCK:
                prm = load_prompt_state()
                doc = load_doc()
                old_prompt_md = str(prm.get("prompt_md") or "").strip()
                old_banner_md = str(prm.get("banner_md") or "").strip()
                old_attempt_id = str(prm.get("attempt_id") or "")

                if body.get("clear_board"):
                    doc = {
                        "rev": int(doc.get("rev", 0)) + 1,
                        "cur": 0,
                        "problem_id": body.get("problem_id") or prm.get("problem_id", "scratch"),
                        "attempt_id": body.get("attempt_id") or f"att_{int(time.time())}",
                        "pages": [[]],
                        "saved_at": time.time(),
                    }
                    _atomic_json(_active_dir() / "strokes.json", doc)
                    _render_and_publish(doc)
                elif "problem_id" in body or "attempt_id" in body:
                    new_prob = body.get("problem_id", doc.get("problem_id", "scratch"))
                    new_att = body.get("attempt_id", doc.get("attempt_id", "att_init"))
                    if new_prob != doc.get("problem_id", "scratch") or new_att != doc.get("attempt_id", "att_init"):
                        doc["rev"] = int(doc.get("rev", 0)) + 1
                    doc["problem_id"] = new_prob
                    doc["attempt_id"] = new_att
                    _atomic_json(_active_dir() / "strokes.json", doc)

                if body.get("clear_tutor_feed"):
                    prm["tutor_feed"] = []

                annotations = list(prm.get("annotations") or [])
                if body.get("clear_annotations") or body.get("clear_board"):
                    annotations = []
                added_ann: dict[str, Any] | None = None
                if "add_annotation" in body:
                    ann = dict(body["add_annotation"])
                    target = str(ann.get("target", ""))
                    raw_page_idx = int(ann.get("page", doc.get("cur", 0) + 1)) - 1
                    pages = doc.get("pages") or [[]]
                    clamped_idx = max(0, min(len(pages) - 1, raw_page_idx))
                    strokes = pages[clamped_idx]
                    bbox, label_resolved = resolve_grid_or_cluster_bbox(strokes, target)
                    if bbox is not None:
                        ann["bbox"] = bbox
                        ann["cluster_id"] = label_resolved
                    ann["page"] = clamped_idx + 1
                    annotations.append(ann)
                    added_ann = ann

                if "append_references" in body:
                    refs = list(prm.get("references") or [])
                    refs.extend(body["append_references"])
                    prm["references"] = refs

                for key in ("problem_id", "attempt_id", "mode_badge", "prompt_md", "banner_md", "references"):
                    if key in body:
                        prm[key] = body[key]
                prm["annotations"] = annotations

                eff_prob = str(prm.get("problem_id") or "scratch")
                eff_badge = str(prm.get("mode_badge") or "StudyBoard")
                if "prompt_md" in body:
                    new_prompt_md = str(prm.get("prompt_md") or "").strip()
                    if new_prompt_md and (
                        new_prompt_md != old_prompt_md
                        or str(prm.get("attempt_id") or "") != old_attempt_id
                        or bool(body.get("clear_board"))
                    ):
                        p_title = f"{eff_badge} · {eff_prob}" if eff_prob and eff_prob != "scratch" else eff_badge
                        _append_tutor_feed(
                            prm,
                            kind="problem",
                            title=p_title,
                            problem_id=eff_prob,
                            markdown_latex=new_prompt_md,
                        )
                if "banner_md" in body:
                    new_banner_md = str(prm.get("banner_md") or "").strip()
                    if new_banner_md and (new_banner_md != old_banner_md or added_ann is not None):
                        if added_ann is not None:
                            raw_kind = str(added_ann.get("kind") or "warning")
                            f_kind = "clarify" if raw_kind == "clarify" else ("verified" if raw_kind == "verified" else "feedback")
                            tag = str(added_ann.get("cluster_id") or added_ann.get("target") or "").strip()
                            b_title = f"Feedback [{tag}]" if tag else "Feedback"
                        else:
                            f_kind = "feedback"
                            b_title = "Feedback"
                        _append_tutor_feed(
                            prm,
                            kind=f_kind,
                            title=b_title,
                            problem_id=eff_prob,
                            markdown_latex=new_banner_md,
                        )
                if "add_tutor_message" in body:
                    tmsg = body["add_tutor_message"]
                    _append_tutor_feed(
                        prm,
                        kind=str(tmsg.get("kind") or "question"),
                        title=str(tmsg.get("title") or "Tutor"),
                        problem_id=eff_prob,
                        markdown_latex=str(tmsg["content_md"]),
                    )

                prm["updated_at"] = time.time()
                _atomic_json(_active_dir() / "prompt.json", prm)
                feed_tail = (prm.get("tutor_feed") or [])[-1]["markdown_latex"] if prm.get("tutor_feed") else ""
                (legacy_studyboard_dir() / "prompt.txt").write_text(
                    prm.get("banner_md") or prm.get("prompt_md") or feed_tail, encoding="utf-8"
                )
            return self._send_json(200, {"ok": True, "prompt": prm, "doc_rev": doc["rev"]})

        return self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)
        if not self._check_auth(q):
            return self._send_json(403, {"error": "forbidden"})

        if parsed.path == "/api/resume":
            body = self._read_json(allow_empty=True)
            if body is None:
                return self._send_json(400, {"error": "invalid JSON object payload"})
            folder = str(body.get("folder") or "")
            base_att = (board_data_dir() / "attempts").resolve()
            sf = (base_att / folder / "strokes.json").resolve()
            if not str(sf).startswith(str(base_att) + os.sep) or not sf.is_file():
                return self._send_json(404, {"error": "archived strokes not found"})
            with STATE_LOCK:
                cur_doc = load_doc()
                saved_doc = json.loads(sf.read_text(encoding="utf-8"))
                saved_doc["rev"] = int(cur_doc.get("rev", 0)) + 1
                saved_doc["saved_at"] = time.time()
                _atomic_json(_active_dir() / "strokes.json", saved_doc)
                views = _render_and_publish(saved_doc)
            return self._send_json(200, {"ok": True, "rev": saved_doc["rev"], "pages": len(saved_doc.get("pages", [[]])), "views": views})

        if parsed.path == "/api/submit":
            body = self._read_json(allow_empty=True)
            if body is None:
                return self._send_json(400, {"error": "invalid JSON object payload"})
            intent = body.get("intent") if body.get("intent") in ("submit", "hint", "clarify") else "submit"
            note = str(body.get("note") or "").strip()

            with SUBMIT_COND:
                doc = load_doc()
                if isinstance(body.get("pages"), list):
                    doc["rev"] = int(doc.get("rev", 0)) + 1
                    doc["pages"] = body["pages"]
                    doc["cur"] = max(0, min(len(body["pages"]) - 1, int(body.get("cur", 0))))
                    _atomic_json(_active_dir() / "strokes.json", doc)

                sub = load_submit_state()
                seq = int(sub.get("seq", 0)) + 1
                prob_id = _safe_slug(str(doc.get("problem_id") or "scratch"))
                att_id = _safe_slug(str(doc.get("attempt_id") or "att_init"), fallback="att_init")
                arch_dir = board_data_dir() / "attempts" / prob_id / f"{att_id}_s{seq:03d}"
                arch_dir.mkdir(parents=True, exist_ok=True)
                _atomic_json(arch_dir / "strokes.json", doc)

                cur_page = int(doc.get("cur", 0)) + 1
                page_views: list[dict[str, Any]] = []
                for p_idx, p_strokes in enumerate(doc.get("pages") or [[]], 1):
                    v = render_page_views(p_strokes, arch_dir, prefix=f"page-{p_idx:03d}")
                    page_views.append(v | {"page": p_idx})
                _render_and_publish(doc, page_1based=cur_page)

                active_view = next((v for v in page_views if v["page"] == cur_page), page_views[0])
                event = {
                    "seq": seq,
                    "intent": intent,
                    "note": note,
                    "problem_id": prob_id,
                    "attempt_id": att_id,
                    "active_page": cur_page,
                    "total_pages": len(page_views),
                    "archive_dir": str(arch_dir),
                    "focus_png": active_view["focus_png"],
                    "full_png": active_view["full_png"],
                    "tutor_png": active_view["tutor_png"],
                    "clusters": active_view["clusters"],
                    "submitted_at": time.time(),
                }
                new_sub = {"seq": seq, "last": event}
                _atomic_json(_active_dir() / "submit.json", new_sub)
                SUBMIT_COND.notify_all()

            return self._send_json(200, {"ok": True, "submit": event})

        return self._send_json(404, {"error": "not found"})


def main() -> None:
    tok = get_or_create_token()
    StudyBoardHandler.token = tok
    port = studyboard_port()
    srv = ThreadingHTTPServer(("0.0.0.0", port), StudyBoardHandler)
    print(f"StudyBoard v2 listening on http://0.0.0.0:{port}")
    print(f"iPad whiteboard URL: {board_url()}")
    print(f"Knowledge explorer:  {explorer_url()}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
