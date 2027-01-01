"""Math-aware document ingestion, printed-page calibration, hybrid FTS5 search, and scanned page rendering."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pymupdf as fitz
import yaml

from .config import library_dir, repo_root
from .db import now_iso

BLOCK_HEADER_RE = re.compile(
    r"^(?:(Definition|Theorem|Lemma|Proposition|Corollary|Proof|Example|Exercise|Remark|Question)\s+([0-9]+(?:\.[0-9]+)*)|([0-9]+\.[0-9]+(?:\.[0-9]+)*)\s+(Definition|Theorem|Lemma|Proposition|Corollary|Example|Exercise|Remark)\b)",
    re.MULTILINE,
)

LATEX_TOKEN_RE = re.compile(
    r"(\\[A-Za-z]+|[∑∏∫√∞≤≥≠≈∈∉⊂⊆∪∩→⇒⇔∀∃∂∇θλμσπ]|_\{[^}]+\}|\^\{[^}]+\})"
)


def extract_latex_tokens(text: str) -> str:
    tokens = LATEX_TOKEN_RE.findall(text)
    return " ".join(dict.fromkeys(tokens))[:1000]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def validate_source_id(source_id: str) -> str:
    """Ensure source_id is a single safe directory name inside library_dir()."""
    sid = source_id.strip()
    if not SOURCE_ID_RE.fullmatch(sid) or ".." in sid:
        raise ValueError(f"Invalid source_id {source_id!r}: must match [A-Za-z0-9][A-Za-z0-9._-]{{0,127}} without '..'")
    lib_root = library_dir().resolve()
    cand = (lib_root / sid).resolve()
    if not cand.is_relative_to(lib_root) or cand == lib_root:
        raise ValueError(f"Invalid source_id {source_id!r}: escapes library directory")
    return sid


def detect_pdf_text_and_offset(doc: fitz.Document) -> tuple[bool, int]:
    """Detect whether a PDF has an embedded text layer and estimate printed-page offset."""
    n_pages = len(doc)
    if n_pages == 0:
        return False, 0
    if n_pages <= 6:
        sample_indices = list(range(n_pages))
    else:
        sample_indices = sorted({0, *[idx for idx in (5, 15, 25, 40, 80) if idx < n_pages]})
    total_chars = 0
    candidate_offsets: list[int] = []

    for pno in sample_indices:
        txt = doc[pno].get_text("text").strip()
        total_chars += len(txt)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        for edge_line in (lines[:2] + lines[-2:]):
            m = re.match(r"^(?:This is page\s+)?([1-9][0-9]{0,3})$", edge_line)
            if m:
                printed = int(m.group(1))
                off = (pno + 1) - printed
                if -5 <= off <= 60:
                    candidate_offsets.append(off)

    min_chars = min(250, max(20, 35 * len(sample_indices)))
    has_text = total_chars >= min_chars
    if candidate_offsets:
        # Mode of detected offsets
        offset = max(set(candidate_offsets), key=candidate_offsets.count)
    else:
        offset = 0
    return has_text, offset


_INGEST_THREAD_LOCKS_GUARD = threading.Lock()
_INGEST_THREAD_LOCKS: dict[str, threading.Lock] = {}


@contextmanager
def _source_ingest_lock(dest_dir: Path, source_id: str) -> Iterator[None]:
    """Serialize staging, DB indexing, commit, and atomic PDF replacement per source_id across threads and processes."""
    with _INGEST_THREAD_LOCKS_GUARD:
        tlock = _INGEST_THREAD_LOCKS.setdefault(source_id, threading.Lock())
    with tlock:
        lock_path = dest_dir / ".ingest.lock"
        with open(lock_path, "a+", encoding="utf-8") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def ingest_pdf(
    con: sqlite3.Connection,
    *,
    source_id: str,
    pdf_path: Path,
    title: str,
    authors: str = "",
    year: int | None = None,
    page_offset: int | None = None,
    academic_level: str = "honors",
    role_notes: str = "",
    copy_to_library: bool = True,
) -> dict[str, Any]:
    """Ingest a PDF into ~/LearningsData/library/<source_id>/ and index chunks + TOC in SQLite."""
    source_id = validate_source_id(source_id)
    src = pdf_path.expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source PDF not found: {src}")

    dest_dir = library_dir() / source_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "pages").mkdir(exist_ok=True)
    (dest_dir / "rendered").mkdir(exist_ok=True)

    with _source_ingest_lock(dest_dir, source_id):
        return _ingest_pdf_locked(
            con,
            source_id=source_id,
            src=src,
            dest_dir=dest_dir,
            title=title,
            authors=authors,
            year=year,
            page_offset=page_offset,
            academic_level=academic_level,
            role_notes=role_notes,
            copy_to_library=copy_to_library,
        )


def _ingest_pdf_locked(
    con: sqlite3.Connection,
    *,
    source_id: str,
    src: Path,
    dest_dir: Path,
    title: str,
    authors: str,
    year: int | None,
    page_offset: int | None,
    academic_level: str,
    role_notes: str,
    copy_to_library: bool,
) -> dict[str, Any]:
    prev_src = con.execute(
        "SELECT sha256, page_offset FROM doc_sources WHERE source_id = ?",
        (source_id,),
    ).fetchone()

    stored_pdf = dest_dir / "source.pdf"
    meta_path = dest_dir / "meta.json"
    prev_meta_bytes = meta_path.read_bytes() if meta_path.is_file() else None
    staged_pdf: Path | None = None
    backup_pdf: Path | None = None
    replaced_stored = False
    created_stored = False
    wrote_meta = False
    committed = False
    doc: fitz.Document | None = None
    try:
        src_digest = sha256_file(src)
        if copy_to_library and (not stored_pdf.exists() or sha256_file(stored_pdf) != src_digest):
            fd, tmp_str = tempfile.mkstemp(dir=str(dest_dir), prefix=".source.pdf.", suffix=".tmp")
            staged_pdf = Path(tmp_str)
            os.close(fd)
            shutil.copy2(src, staged_pdf)
        open_target = staged_pdf if staged_pdf is not None else (stored_pdf if stored_pdf.exists() else src)
        digest = sha256_file(open_target)
        same_digest = bool(prev_src and prev_src["sha256"] == digest)
        final_pdf_path = stored_pdf if (copy_to_library or stored_pdf.exists()) else src

        doc = fitz.open(str(open_target))
        total_pages = len(doc)
        has_text, detected_offset = detect_pdf_text_and_offset(doc)
        final_offset = detected_offset if page_offset is None else int(page_offset)
        toc = doc.get_toc()  # [[lvl, title, pdf_page_1based], ...]
        ts = now_iso()

        con.execute(
            """
            INSERT INTO doc_sources (
                source_id, title, authors, year, format, provenance_tier,
                has_text_layer, total_pdf_pages, sha256, local_path,
                page_offset, academic_level, notes, ingested_at
            ) VALUES (?, ?, ?, ?, 'pdf', 'inspected_full', ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
                title = excluded.title,
                authors = excluded.authors,
                year = excluded.year,
                provenance_tier = 'inspected_full',
                has_text_layer = excluded.has_text_layer,
                total_pdf_pages = excluded.total_pdf_pages,
                sha256 = excluded.sha256,
                local_path = excluded.local_path,
                page_offset = excluded.page_offset,
                academic_level = excluded.academic_level,
                notes = excluded.notes,
                ingested_at = excluded.ingested_at
            """,
            (
                source_id,
                title,
                authors,
                year,
                1 if has_text else 0,
                total_pages,
                digest,
                str(final_pdf_path),
                final_offset,
                academic_level,
                role_notes,
                ts,
            ),
        )

        # Preserve verified VLM transcriptions (`::vlm_p`) across re-ingests:
        # - unchanged PDF bytes: keep active in both doc_chunks and doc_chunks_fts (adjusting printed pages on offset change)
        # - changed PDF bytes: retain in doc_chunks marked invalidated (`[INVALIDATED: ...]`), drop from FTS, and report count
        vlm_pattern = f"{source_id}::vlm_p%"
        invalidated_transcriptions_retained = 0
        con.execute(
            "DELETE FROM doc_chunks WHERE source_id = ? AND chunk_id NOT LIKE ?",
            (source_id, vlm_pattern),
        )
        con.execute(
            "DELETE FROM doc_chunks_fts WHERE source_id = ? AND chunk_id NOT LIKE ?",
            (source_id, vlm_pattern),
        )
        if same_digest:
            if int(prev_src["page_offset"]) != final_offset:
                con.execute(
                    """
                    UPDATE doc_chunks
                    SET printed_page_start = pdf_page_start - ?,
                        printed_page_end = pdf_page_end - ?
                    WHERE source_id = ? AND chunk_id LIKE ?
                    """,
                    (final_offset, final_offset, source_id, vlm_pattern),
                )
        else:
            con.execute(
                "DELETE FROM doc_chunks_fts WHERE source_id = ? AND chunk_id LIKE ?",
                (source_id, vlm_pattern),
            )
            inv_cur = con.execute(
                """
                UPDATE doc_chunks
                SET section = '[INVALIDATED: PDF SHA-256 changed]',
                    content_md = CASE
                        WHEN content_md LIKE '[INVALIDATED:%' THEN content_md
                        ELSE '[INVALIDATED: PDF SHA-256 changed; re-verify before citing]\n' || content_md
                    END
                WHERE source_id = ? AND chunk_id LIKE ?
                """,
                (source_id, vlm_pattern),
            )
            invalidated_transcriptions_retained = max(0, int(inv_cur.rowcount or 0))

        chunks_written = 0

        # Index embedded PDF bookmarks/TOC entries first (skipping dummy DJVU 'a000' or negative page markers)
        for idx, entry in enumerate(toc):
            lvl, heading, pdf_pg = entry[0], entry[1].strip(), int(entry[2])
            if pdf_pg < 1 or re.fullmatch(r"[a-zA-Z]\d{3,4}", heading):
                continue
            printed_pg = pdf_pg - final_offset
            cid = f"{source_id}::toc::{idx:04d}"
            con.execute(
                """
                INSERT INTO doc_chunks (
                    chunk_id, source_id, chunk_type, label_number, chapter, section,
                    printed_page_start, printed_page_end, pdf_page_start, pdf_page_end,
                    content_md, latex_tokens
                ) VALUES (?, ?, 'toc_entry', ?, ?, ?, ?, ?, ?, ?, ?, '')
                """,
                (
                    cid,
                    source_id,
                    f"TOC-L{lvl}",
                    heading if lvl == 1 else "",
                    heading,
                    printed_pg,
                    printed_pg,
                    pdf_pg,
                    pdf_pg,
                    f"[TOC Level {lvl}] {heading} (printed p. {printed_pg}, PDF p. {pdf_pg})",
                ),
            )
            con.execute(
                """
                INSERT INTO doc_chunks_fts (chunk_id, source_id, label_number, chapter, section, content_md, latex_tokens)
                VALUES (?, ?, ?, ?, ?, ?, '')
                """,
                (cid, source_id, f"TOC-L{lvl}", heading if lvl == 1 else "", heading, heading),
            )
            chunks_written += 1

        current_chapter = ""
        if has_text:
            for pno in range(total_pages):
                pdf_pg = pno + 1
                printed_pg = pdf_pg - final_offset
                raw_txt = doc[pno].get_text("text")
                clean_txt = _clean_page_text(raw_txt)
                if not clean_txt:
                    continue

                (dest_dir / "pages" / f"page_{pdf_pg:04d}.md").write_text(clean_txt, encoding="utf-8")

                ch_m = re.search(r"^(?:Chapter\s+\d+|^\d+\s+[A-Z][^\n]{3,60})", clean_txt, re.MULTILINE)
                if ch_m:
                    current_chapter = ch_m.group(0).strip()[:80]

                for sub_idx, seg in enumerate(_split_math_blocks(clean_txt)):
                    cid = f"{source_id}::p{pdf_pg:04d}::c{sub_idx:02d}"
                    ltoks = extract_latex_tokens(seg["text"])
                    con.execute(
                        """
                        INSERT INTO doc_chunks (
                            chunk_id, source_id, chunk_type, label_number, chapter, section,
                            printed_page_start, printed_page_end, pdf_page_start, pdf_page_end,
                            content_md, latex_tokens
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            cid,
                            source_id,
                            seg["type"],
                            seg["label"],
                            current_chapter,
                            seg["label"] or "",
                            printed_pg,
                            printed_pg,
                            pdf_pg,
                            pdf_pg,
                            seg["text"],
                            ltoks,
                        ),
                    )
                    con.execute(
                        """
                        INSERT INTO doc_chunks_fts (
                            chunk_id, source_id, label_number, chapter, section, content_md, latex_tokens
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (cid, source_id, seg["label"] or "", current_chapter, seg["label"] or "", seg["text"], ltoks),
                    )
                    chunks_written += 1

        meta_out = {
            "source_id": source_id,
            "title": title,
            "authors": authors,
            "year": year,
            "sha256": digest,
            "total_pdf_pages": total_pages,
            "has_text_layer": has_text,
            "page_offset": final_offset,
            "toc_entries": len(toc),
            "chunks_indexed": chunks_written,
            "invalidated_transcriptions_retained": invalidated_transcriptions_retained,
            "ingested_at": ts,
        }
        doc.close()
        doc = None

        if staged_pdf is not None:
            if stored_pdf.exists():
                bfd, bak_str = tempfile.mkstemp(dir=str(dest_dir), prefix=".source.pdf.bak.", suffix=".tmp")
                backup_pdf = Path(bak_str)
                os.close(bfd)
                shutil.copy2(stored_pdf, backup_pdf)
                os.replace(staged_pdf, stored_pdf)
                staged_pdf = None
                replaced_stored = True
            else:
                os.replace(staged_pdf, stored_pdf)
                staged_pdf = None
                created_stored = True

        meta_path.write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
        wrote_meta = True
        _sync_catalog_yaml(con)
        con.commit()
        committed = True

        if prev_src and not same_digest:
            for old_png in (dest_dir / "rendered").glob("*.png"):
                try:
                    old_png.unlink()
                except OSError:
                    pass
    except BaseException:
        if committed:
            raise
        con.rollback()
        if replaced_stored and backup_pdf is not None and backup_pdf.exists():
            try:
                os.replace(backup_pdf, stored_pdf)
            except OSError:
                pass
        elif created_stored and stored_pdf.exists():
            try:
                stored_pdf.unlink()
            except OSError:
                pass
        if wrote_meta:
            try:
                if prev_meta_bytes is not None:
                    meta_path.write_bytes(prev_meta_bytes)
                elif meta_path.exists():
                    meta_path.unlink()
            except OSError:
                pass
        raise
    finally:
        if doc is not None:
            doc.close()
        for tmp_file in (staged_pdf, backup_pdf):
            if tmp_file is not None and tmp_file.exists():
                try:
                    tmp_file.unlink()
                except OSError:
                    pass

    return meta_out


def _clean_page_text(raw: str) -> str:
    lines = []
    for ln in raw.splitlines():
        s = ln.rstrip()
        if s.startswith("This is page ") or s.startswith("Printer: Opaque this"):
            continue
        lines.append(s)
    return "\n".join(lines).strip()


def _split_math_blocks(page_text: str) -> list[dict[str, str | None]]:
    """Split a page along Theorem/Definition/Lemma/Proof/Example/Remark/Exercise boundaries."""
    matches = list(BLOCK_HEADER_RE.finditer(page_text))
    if not matches:
        return [{"type": "prose", "label": None, "text": page_text}]

    segments: list[dict[str, str | None]] = []
    if matches[0].start() > 0:
        lead = page_text[: matches[0].start()].strip()
        if lead:
            segments.append({"type": "prose", "label": None, "text": lead})

    type_map = {
        "definition": "definition",
        "theorem": "theorem",
        "lemma": "lemma",
        "proposition": "proposition",
        "corollary": "corollary",
        "proof": "proof",
        "example": "example",
        "exercise": "exercise",
        "remark": "remark",
        "question": "exercise",
    }
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(page_text)
        chunk_txt = page_text[start:end].strip()
        if m.group(1):
            kw, num = m.group(1), m.group(2)
        else:
            kw, num = m.group(4), m.group(3)
        kind_raw = kw.lower()
        label = f"{kw} {num}"
        segments.append(
            {
                "type": type_map.get(kind_raw, "prose"),
                "label": label,
                "text": chunk_txt,
            }
        )
    return segments


def render_source_pages(
    con: sqlite3.Connection,
    source_id: str,
    printed_page_start: int,
    printed_page_end: int | None = None,
    use_pdf_page_numbers: bool = False,
    dpi: int = 170,
) -> dict[str, Any]:
    """Render exact calibrated pages of a local PDF (especially scanned textbooks) to PNG for VLM inspection."""
    source_id = validate_source_id(source_id)
    src = con.execute("SELECT * FROM doc_sources WHERE source_id = ?", (source_id,)).fetchone()
    if not src or not src["local_path"]:
        raise ValueError(f"Source {source_id!r} is not locally ingested (provenance={src['provenance_tier'] if src else 'missing'})")

    p_end = printed_page_end if printed_page_end is not None else printed_page_start
    if p_end - printed_page_start > 8:
        raise ValueError("Render at most 9 pages per call to preserve vision context hygiene.")

    offset = 0 if use_pdf_page_numbers else int(src["page_offset"])
    out_dir = library_dir() / source_id / "rendered"
    out_dir.mkdir(parents=True, exist_ok=True)
    digest_tag = str(src["sha256"] or "nohash")[:12]

    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    rendered = []
    doc = fitz.open(src["local_path"])
    try:
        for pg in range(printed_page_start, p_end + 1):
            pdf_pg = pg + offset
            if pdf_pg < 1 or pdf_pg > len(doc):
                continue
            printed_num = pdf_pg - int(src["page_offset"])
            out_png = out_dir / f"pdf_{pdf_pg:04d}_printed_{printed_num:04d}_{digest_tag}.png"
            if not out_png.exists():
                pix = doc[pdf_pg - 1].get_pixmap(matrix=mat, alpha=False)
                pix.save(str(out_png))
            rendered.append(
                {
                    "printed_page": printed_num,
                    "pdf_page": pdf_pg,
                    "png_path": str(out_png),
                }
            )
    finally:
        if doc is not None:
            doc.close()
    return {
        "source_id": source_id,
        "title": src["title"],
        "page_offset": int(src["page_offset"]),
        "has_text_layer": bool(src["has_text_layer"]),
        "pages": rendered,
    }


def cache_transcribed_chunk(
    con: sqlite3.Connection,
    *,
    source_id: str,
    printed_page: int,
    chunk_type: str,
    content_md: str,
    label_number: str = "",
    chapter: str = "",
    section: str = "",
) -> dict[str, Any]:
    """Cache a verified Markdown+LaTeX transcription of a scanned textbook page/theorem into FTS5."""
    source_id = validate_source_id(source_id)
    src = con.execute("SELECT * FROM doc_sources WHERE source_id = ?", (source_id,)).fetchone()
    if not src:
        raise ValueError(f"Unknown source_id: {source_id}")
    pdf_pg = printed_page + int(src["page_offset"])
    digest = hashlib.sha256(content_md.encode()).hexdigest()[:8]
    cid = f"{source_id}::vlm_p{pdf_pg:04d}::{digest}"
    ltoks = extract_latex_tokens(content_md)

    con.execute(
        """
        INSERT OR REPLACE INTO doc_chunks (
            chunk_id, source_id, chunk_type, label_number, chapter, section,
            printed_page_start, printed_page_end, pdf_page_start, pdf_page_end,
            content_md, latex_tokens
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (cid, source_id, chunk_type, label_number, chapter, section, printed_page, printed_page, pdf_pg, pdf_pg, content_md, ltoks),
    )
    con.execute("DELETE FROM doc_chunks_fts WHERE chunk_id = ?", (cid,))
    con.execute(
        """
        INSERT INTO doc_chunks_fts (chunk_id, source_id, label_number, chapter, section, content_md, latex_tokens)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (cid, source_id, label_number, chapter, section, content_md, ltoks),
    )
    return {"chunk_id": cid, "source_id": source_id, "printed_page": printed_page, "pdf_page": pdf_pg}


def search_sources(
    con: sqlite3.Connection,
    query: str,
    source_ids: list[str] | None = None,
    chunk_types: list[str] | None = None,
    exact_label: str | None = None,
    top_k: int = 6,
) -> dict[str, Any]:
    """Hybrid Math-IR lookup: exact theorem/remark label first, then FTS5 BM25 + LaTeX tokens."""
    results: list[dict[str, Any]] = []

    if exact_label:
        exact_sql = """
            SELECT dc.*, ds.title AS source_title, ds.provenance_tier, ds.sha256
            FROM doc_chunks dc
            JOIN doc_sources ds ON ds.source_id = dc.source_id
            WHERE LOWER(dc.label_number) = LOWER(?)
              AND COALESCE(dc.section, '') NOT LIKE '[INVALIDATED:%'
        """
        exact_params: list[Any] = [exact_label.strip()]
        if source_ids:
            exact_sql += f" AND dc.source_id IN ({','.join('?' for _ in source_ids)})"
            exact_params.extend(source_ids)
        if chunk_types:
            exact_sql += f" AND dc.chunk_type IN ({','.join('?' for _ in chunk_types)})"
            exact_params.extend(chunk_types)
        exact_sql += " LIMIT ?"
        exact_params.append(top_k)
        rows = con.execute(exact_sql, exact_params).fetchall()
        results.extend(dict(r) for r in rows)

    if len(results) < top_k and query.strip():
        # Sanitize FTS5 query tokens safely
        words = [w for w in re.findall(r"[A-Za-z0-9_\\^]+", query) if len(w) >= 2]
        if words:
            fts_q = " OR ".join(f'"{w}"' for w in words[:10])
            sql = """
                SELECT dc.*, ds.title AS source_title, ds.provenance_tier, ds.sha256,
                       bm25(doc_chunks_fts, 0.0, 0.0, 6.0, 2.5, 2.5, 1.0, 3.0) AS rank_score
                FROM doc_chunks_fts
                JOIN doc_chunks dc ON dc.chunk_id = doc_chunks_fts.chunk_id
                JOIN doc_sources ds ON ds.source_id = dc.source_id
                WHERE doc_chunks_fts MATCH ?
            """
            params: list[Any] = [fts_q]
            if source_ids:
                sql += f" AND dc.source_id IN ({','.join('?' for _ in source_ids)})"
                params.extend(source_ids)
            if chunk_types:
                sql += f" AND dc.chunk_type IN ({','.join('?' for _ in chunk_types)})"
                params.extend(chunk_types)
            sql += " ORDER BY rank_score LIMIT ?"
            params.append(top_k)

            seen = {r["chunk_id"] for r in results}
            for r in con.execute(sql, params).fetchall():
                if r["chunk_id"] not in seen:
                    results.append(dict(r))

    # Also surface any scanned `inspected_full` sources lacking text layer so tutor knows it can call render_source_pages
    scanned = con.execute(
        "SELECT source_id, title, page_offset, total_pdf_pages, notes FROM doc_sources WHERE has_text_layer = 0"
    ).fetchall()

    return {
        "query": query,
        "hits": results[:top_k],
        "scanned_sources_available_for_page_render": [dict(s) for s in scanned],
    }


def _sync_catalog_yaml(con: sqlite3.Connection) -> None:
    """Write bibliographic & provenance metadata (without private local raw contents) to resources/catalog.yaml."""
    cat_path = repo_root() / "resources" / "catalog.yaml"
    cat_path.parent.mkdir(parents=True, exist_ok=True)
    existing_by_id: dict[str, dict[str, Any]] = {}
    if cat_path.is_file():
        loaded = yaml.safe_load(cat_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded, dict):
            for entry in loaded.get("sources") or []:
                if isinstance(entry, dict) and entry.get("source_id"):
                    existing_by_id[str(entry["source_id"])] = dict(entry)

    rows = con.execute(
        """
        SELECT source_id, title, authors, year, format, provenance_tier,
               has_text_layer, total_pdf_pages, sha256, page_offset, academic_level, notes
        FROM doc_sources ORDER BY source_id
        """
    ).fetchall()
    merged_by_id = dict(existing_by_id)
    for r in rows:
        merged_by_id[str(r["source_id"])] = dict(r) | {"has_text_layer": bool(r["has_text_layer"])}
    doc = {"sources": [merged_by_id[sid] for sid in sorted(merged_by_id)]}
    cat_path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
