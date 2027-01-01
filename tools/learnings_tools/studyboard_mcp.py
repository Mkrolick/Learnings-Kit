"""studyboard-mcp: Agent-agnostic MCP server for StudyBoard v2 (works in Claude Code, Codex, agy, OpenCode)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from .config import board_data_dir, studyboard_port
from .studyboard_daemon import board_url, explorer_url, get_or_create_token

mcp = MCPServer("studyboard-mcp", log_level="WARNING")


def _base_local() -> str:
    return f"http://127.0.0.1:{studyboard_port()}"


def ensure_daemon_running() -> None:
    try:
        with urllib.request.urlopen(_base_local() + "/api/health", timeout=1.5) as resp:
            if resp.status == 200:
                return
    except Exception:
        pass

    log_f = board_data_dir() / "daemon.log"
    with open(log_f, "a", encoding="utf-8") as lf:
        subprocess.Popen(
            [sys.executable, "-m", "learnings_tools.studyboard_daemon"],
            stdout=lf,
            stderr=lf,
            start_new_session=True,
        )
    for _ in range(25):
        time.sleep(0.15)
        try:
            with urllib.request.urlopen(_base_local() + "/api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            continue
    raise RuntimeError("Failed to start local StudyBoard v2 daemon on port " + str(studyboard_port()))


def _api(path: str, method: str = "GET", payload: dict[str, Any] | None = None, timeout: float = 10.0) -> dict[str, Any]:
    ensure_daemon_running()
    tok = get_or_create_token()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(_base_local() + path, data=data, method=method)
    req.add_header("x-board-key", tok)
    if data is not None:
        req.add_header("content-type", "application/json; charset=utf-8")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@mcp.tool()
def board_status() -> str:
    """Start StudyBoard v2 daemon if needed and return the iPad connection URL, active problem, and last submit seq."""
    st = _api("/api/state")
    return json.dumps(
        {
            "url": board_url(),
            "explorer_url": explorer_url(),
            "problem_id": st["doc"].get("problem_id"),
            "current_page": int(st["doc"].get("cur", 0)) + 1,
            "total_pages": len(st["doc"].get("pages", [[]])),
            "last_submit_seq": st["submit"].get("seq", 0),
            "tutor_feed_count": len(st["prompt"].get("tutor_feed", [])),
        },
        indent=2,
    )


@mcp.tool()
def present_problem(
    problem_id: str,
    prompt_markdown_latex: str,
    mode_badge: str = "Problem Set",
    clear_board: bool = True,
    references: list[dict[str, str]] | None = None,
) -> str:
    """Display a KaTeX-typeset problem on the iPad whiteboard and optionally reset the canvas for a fresh attempt."""
    attempt_id = f"att_{int(time.time())}"
    refs_out = []
    refs_dir = board_data_dir() / "active" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    for idx, rf in enumerate(references or []):
        item = {"title": rf.get("title", ""), "content_md": rf.get("content_md", "")}
        img_path = rf.get("image_path")
        if img_path and Path(img_path).is_file():
            fname = f"ref_{attempt_id}_{idx}{Path(img_path).suffix}"
            shutil.copy2(img_path, refs_dir / fname)
            item["image_url"] = f"/static/{fname}"
        refs_out.append(item)

    res = _api(
        "/api/prompt",
        method="PUT",
        payload={
            "problem_id": problem_id,
            "attempt_id": attempt_id,
            "mode_badge": mode_badge,
            "prompt_md": prompt_markdown_latex,
            "banner_md": "",
            "references": refs_out,
            "clear_board": clear_board,
            "clear_annotations": True,
        },
    )
    st = _api("/api/state")
    return json.dumps(
        {
            "presented": True,
            "board_url": board_url(),
            "problem_id": problem_id,
            "attempt_id": attempt_id,
            "baseline_submit_seq": st["submit"].get("seq", 0),
            "doc_rev": res.get("doc_rev"),
        },
        indent=2,
    )


@mcp.tool()
def wait_for_submission(since_seq: int | None = None, timeout_seconds: int = 300) -> str:
    """Wait until the student taps `Submit ↑` or `Hint ?` on the iPad, then return `focus_png`, `tutor_png`, and `[S1..Sk]` clusters."""
    if since_seq is None:
        st = _api("/api/state")
        since_seq = int(st["submit"].get("seq", 0))
    res = _api(f"/api/wait?since={since_seq}&timeout={timeout_seconds}", timeout=timeout_seconds + 10.0)
    return json.dumps(res, indent=2)


@mcp.tool()
def get_board_snapshot(page: int | None = None) -> str:
    """Inspect the current iPad page without waiting for Submit; returns `focus_png`, `full_png`, and `[S1..Sk]` `tutor_png`."""
    q = f"?page={page}" if page else ""
    res = _api(f"/api/snapshot{q}")
    return json.dumps(res, indent=2)


@mcp.tool()
def annotate_region(
    target_cluster_or_label: str,
    banner_markdown_latex: str,
    kind: str = "warning",
    short_tag: str = "",
    page: int | None = None,
    clear_previous: bool = True,
) -> str:
    """Highlight a specific stroke cluster (e.g. `S3`) on the iPad in amber/blue/green and show a KaTeX Socratic question/hint banner."""
    ann: dict[str, Any] = {
        "target": target_cluster_or_label,
        "kind": kind if kind in ("warning", "clarify", "verified") else "warning",
        "short_tag": short_tag,
    }
    if page is not None:
        ann["page"] = page
    res = _api(
        "/api/prompt",
        method="PUT",
        payload={
            "banner_md": banner_markdown_latex,
            "clear_annotations": clear_previous,
            "add_annotation": ann,
        },
    )
    return json.dumps({"annotated": True, "target": target_cluster_or_label, "annotations": res["prompt"]["annotations"]}, indent=2)


@mcp.tool()
def clear_annotations(banner_markdown_latex: str = "") -> str:
    """Clear region highlight boxes on the iPad and optionally set or clear the feedback banner."""
    _api("/api/prompt", method="PUT", payload={"clear_annotations": True, "banner_md": banner_markdown_latex})
    return json.dumps({"cleared": True})


@mcp.tool()
def push_reference(title: str, content_markdown_latex: str = "", image_path: str | None = None) -> str:
    """Push a definition, theorem statement, or extracted textbook figure into the iPad's Reference Drawer."""
    refs_dir = board_data_dir() / "active" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, str] = {"title": title, "content_md": content_markdown_latex}
    if image_path and Path(image_path).is_file():
        fname = f"ref_{int(time.time() * 1000)}{Path(image_path).suffix}"
        shutil.copy2(image_path, refs_dir / fname)
        item["image_url"] = f"/static/{fname}"
    res = _api("/api/prompt", method="PUT", payload={"append_references": [item]})
    return json.dumps({"pushed": True, "total_references": len(res["prompt"].get("references", []))}, indent=2)


@mcp.tool()
def post_tutor_note(
    markdown_latex: str,
    title: str = "Tutor",
    kind: str = "question",
    clear_previous_feed: bool = False,
) -> str:
    """Push a KaTeX-typeset Socratic question, derivation, theorem, or hint into the live StudyBoard Tutor Feed drawer."""
    if not isinstance(markdown_latex, str) or not markdown_latex.strip():
        raise ValueError("markdown_latex must be a non-empty string")
    res = _api(
        "/api/prompt",
        method="PUT",
        payload={
            "clear_tutor_feed": bool(clear_previous_feed),
            "add_tutor_message": {
                "title": title,
                "content_md": markdown_latex,
                "kind": kind,
            },
        },
    )
    prompt_out = res.get("prompt") if isinstance(res, dict) else None
    feed = prompt_out.get("tutor_feed") if isinstance(prompt_out, dict) else None
    feed_seq = int(prompt_out.get("feed_seq") or 0) if isinstance(prompt_out, dict) else 0
    if not isinstance(feed, list) or not feed or feed_seq <= 0:
        raise RuntimeError(
            f"Running StudyBoard daemon on port {studyboard_port()} predates Tutor Feed support and did not store the note; "
            "restart it (`pkill -f 'learnings_tools\\.studyboard_daemon|studyboard-server'` then retry) so the updated daemon starts."
        )
    return json.dumps(
        {
            "posted": True,
            "board_url": board_url(),
            "feed_seq": feed_seq,
            "feed_count": len(feed),
        },
        indent=2,
    )


@mcp.tool()
def list_or_compare_attempts(problem_id: str | None = None) -> str:
    """List archived handwritten submissions for a problem (returning PNG paths for successive-attempt comparison)."""
    q = f"?problem_id={urllib.parse.quote(problem_id)}" if problem_id else ""
    res = _api(f"/api/attempts{q}")
    base = board_data_dir() / "attempts"
    for att in res.get("attempts", []):
        att["png_paths"] = [str(base / att["folder"] / p) for p in att.get("pages", [])]
    return json.dumps(res, indent=2)


@mcp.tool()
def resume_problem(attempt_folder: str) -> str:
    """Reload vector strokes from an earlier attempt folder (e.g. `stat.mle.p02/att_...`) onto the live iPad board."""
    res = _api("/api/resume", method="POST", payload={"folder": attempt_folder})
    return json.dumps(res, indent=2)


@mcp.tool()
def archive_worked_solution(archive_dir: str, star_note: str = "") -> str:
    """Mark a completed attempt archive folder as a starred reference solution."""
    p = Path(archive_dir)
    if not p.is_dir():
        raise FileNotFoundError(f"Attempt archive directory not found: {p}")
    (p / "starred.json").write_text(json.dumps({"starred": True, "note": star_note, "at": time.time()}), encoding="utf-8")
    return json.dumps({"starred": True, "archive_dir": str(p)})


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
