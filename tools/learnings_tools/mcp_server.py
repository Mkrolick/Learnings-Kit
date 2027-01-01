"""learnings-mcp: Deterministic MCP server for knowledge graph, mastery, FSRS-6+FIRe, and Math-IR."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from .db import connect, now_iso
from .fsrs_fire import build_daily_queue
from .graph import (
    academic_discovery,
    compare_benchmark,
    compute_outer_fringe,
    create_paper_learning_path,
    generate_mermaid_map,
    prerequisite_gaps_for_target,
    sync_graph_to_db,
)
from .ingest import cache_transcribed_chunk, ingest_pdf, render_source_pages, search_sources
from .mastery import (
     _mint_id,
    checkpoint_session,
    export_mastery_snapshot,
    get_grading_rubric,
    get_session_context,
    override_mastery,
    record_attempt,
    resolve_concept_id,
)

mcp = MCPServer("learnings-mcp", log_level="WARNING")


def _json_out(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


@mcp.tool()
def sync_graph() -> str:
    """Validate all canonical subjects/**/*.md and curricula/, check DAG acyclicity, and sync into SQLite."""
    with connect() as con:
        stats = sync_graph_to_db(con)
    return _json_out(stats)


@mcp.tool()
def start_or_resume_session(
    course_id: str | None = None,
    unit_id: str | None = None,
    mode: str = "learn",
    agent_client: str = "cli",
) -> str:
    """Hydrate the bounded 5-layer progressive tutoring context (<8,000 tokens) without loading old chat logs."""
    with connect() as con:
        sync_graph_to_db(con)
        ctx = get_session_context(con, course_id=course_id, unit_id=unit_id, mode=mode, agent_client=agent_client)
    return _json_out(ctx)


@mcp.tool()
def select_problem(
    unit_id: str | None = None,
    concept_id: str | None = None,
    tier: str | None = None,
    mode: str = "problem_set",
    session_id: str | None = None,
) -> str:
    """Select a verified problem. Non-exam modes default to `tier='intermediate'`; Exam mode enforces unseen items (`times_presented == 0`) across all exam tiers unless `tier` is explicitly supplied."""
    with connect() as con:
        ts = now_iso()
        if mode == "exam":
            cid_filter = resolve_concept_id(con, concept_id) if concept_id else None
            exam_tier_filter = tier if (tier is not None and tier != "any") else None
            row = None
            open_attempt_id = None
            for _ in range(8):
                cand_rows = con.execute(
                    """
                    SELECT * FROM problems
                    WHERE pool = 'unseen_assessment' AND times_presented = 0
                      AND (? IS NULL OR unit_id = ?)
                      AND (? IS NULL OR tier = ?)
                    ORDER BY problem_id
                    """,
                    (unit_id, unit_id, exam_tier_filter, exam_tier_filter),
                ).fetchall()
                if cid_filter is not None:
                    cand_rows = [r for r in cand_rows if cid_filter in json.loads(r["concepts_json"] or "[]")]
                if not cand_rows:
                    return _json_out(
                        {
                            "found": False,
                            "error": "No unseen exam problems remaining in pool='unseen_assessment' matching filters.",
                            "unit_id": unit_id,
                            "concept_id": cid_filter,
                            "tier": exam_tier_filter,
                        }
                    )
                cand = cand_rows[0]
                cur = con.execute(
                    """
                    UPDATE problems
                    SET times_presented = times_presented + 1,
                        first_seen_at = COALESCE(first_seen_at, ?)
                    WHERE problem_id = ? AND times_presented = 0
                    """,
                    (ts, cand["problem_id"]),
                )
                if cur.rowcount == 1:
                    row = cand
                    open_attempt_id = _mint_id("att")
                    con.execute(
                        """
                        INSERT INTO problem_attempts (
                            attempt_id, session_id, problem_id, mode, status,
                            assistance_level, outcome, started_at
                        ) VALUES (?, ?, ?, 'exam', 'in_progress', 'none', 'pending', ?)
                        """,
                        (open_attempt_id, session_id, row["problem_id"], ts),
                    )
                    break
            if row is None:
                return _json_out({"found": False, "error": "Concurrent exam problem claim contention; retry."})
            out = dict(row)
            out["found"] = True
            out["open_exam_attempt_id"] = open_attempt_id
            return _json_out(out)

        effective_tier = "intermediate" if tier is None else tier
        tier_param = effective_tier if effective_tier != "any" else None
        pool_filter = "('diagnostic', 'practice')" if mode == "diagnostic" else "('practice', 'diagnostic')"
        rows = con.execute(
            f"""
            SELECT * FROM problems
            WHERE pool IN {pool_filter}
              AND (? IS NULL OR unit_id = ?)
              AND (? IS NULL OR tier = ?)
            ORDER BY times_presented ASC, problem_id ASC
            """,
            (unit_id, unit_id, tier_param, tier_param),
        ).fetchall()
        if concept_id is not None:
            cid = resolve_concept_id(con, concept_id)
            rows = [r for r in rows if cid in json.loads(r["concepts_json"] or "[]")]
        row = rows[0] if rows else None

        if row is None:
            return _json_out({"found": False, "unit_id": unit_id, "concept_id": concept_id, "tier": effective_tier, "mode": mode})

        con.execute(
            """
            UPDATE problems
            SET times_presented = times_presented + 1,
                first_seen_at = COALESCE(first_seen_at, ?)
            WHERE problem_id = ?
            """,
            (ts, row["problem_id"]),
        )
        out = dict(row)
        out["found"] = True
        out["open_exam_attempt_id"] = None
        return _json_out(out)


@mcp.tool()
def peek_grading_rubric(problem_id: str, reason: str = "grade_completed", session_id: str | None = None) -> str:
    """Access quarantined solution/rubric. Blocked automatically while an Exam attempt is still in_progress."""
    with connect() as con:
        res = get_grading_rubric(con, problem_id=problem_id, reason=reason, session_id=session_id)
    return _json_out(res)


@mcp.tool()
def log_attempt_and_update_mastery(
    problem_id: str,
    concept_evaluations: list[dict[str, Any]],
    assistance_level: str,
    outcome: str,
    mode: str = "problem_set",
    session_id: str | None = None,
    attempt_id: str | None = None,
    score_fraction: float | None = None,
    error_categories: list[str] | None = None,
    culprit_concepts: list[str] | None = None,
    board_archive_dir: str | None = None,
    latex_transcript: str | None = None,
    misconceptions_observed: list[dict[str, str]] | None = None,
    misconceptions_resolved: list[str] | None = None,
) -> str:
    """Record an attempt, apply anti-inflation 0-5 mastery rules, run FSRS-6 + FIRe credit propagation, and return ASCII map."""
    with connect() as con:
        res = record_attempt(
            con,
            problem_id=problem_id,
            concept_evaluations=concept_evaluations,
            assistance_level=assistance_level,
            outcome=outcome,
            mode=mode,
            session_id=session_id,
            attempt_id=attempt_id,
            score_fraction=score_fraction,
            error_categories=error_categories,
            culprit_concepts=culprit_concepts,
            board_archive_dir=board_archive_dir,
            latex_transcript=latex_transcript,
            misconceptions_observed=misconceptions_observed,
            misconceptions_resolved=misconceptions_resolved,
        )
    return _json_out(res)


@mcp.tool()
def get_daily_review_plan(available_minutes: int = 45, sync_nextup: bool = False) -> str:
    """Compute prioritized FSRS-6 + FIRe Spaced Repetition Compressed study & review plan for `available_minutes`."""
    with connect() as con:
        plan = build_daily_queue(con, available_minutes=available_minutes, sync_nextup=sync_nextup)
    return _json_out(plan)


@mcp.tool()
def query_graph(
    query_type: str = "outer_fringe",
    target: str | None = None,
    render_pdf: bool = False,
) -> str:
    """Query knowledge graph: `outer_fringe`, `prerequisite_gaps`, `benchmark`, `discovery`, or `map` (`global`/`subject`/`course`/`concept`/`personal-progress`)."""
    with connect() as con:
        sync_graph_to_db(con)
        if query_type == "outer_fringe":
            return _json_out({"outer_fringe": compute_outer_fringe(con, discipline=target)})
        if query_type == "discovery":
            days = int(target) if (target and target.isdigit()) else 90
            return _json_out(academic_discovery(con, days=days))
        if query_type == "prerequisite_gaps":
            if not target:
                raise ValueError("target concept_id required for prerequisite_gaps")
            cid = resolve_concept_id(con, target)
            return _json_out({"target": cid, "gaps": prerequisite_gaps_for_target(con, cid)})
        if query_type == "benchmark":
            return _json_out(compare_benchmark(con, benchmark_id=target or "cmu-stat-ml-honors"))
        if query_type in ("global", "subject", "course", "concept", "personal-progress"):
            return _json_out(generate_mermaid_map(con, view=query_type, target=target, render_pdf=render_pdf))
        raise ValueError(f"Unknown query_type: {query_type}")


@mcp.tool()
def search_library(
    query: str = "",
    source_ids: list[str] | None = None,
    chunk_types: list[str] | None = None,
    exact_label: str | None = None,
    top_k: int = 6,
) -> str:
    """Search ingested textbooks & lecture notes with exact theorem/remark label lookup + FTS5 Math-IR."""
    with connect() as con:
        res = search_sources(
            con,
            query=query,
            source_ids=source_ids,
            chunk_types=chunk_types,
            exact_label=exact_label,
            top_k=top_k,
        )
    return _json_out(res)


@mcp.tool()
def render_textbook_pages(
    source_id: str,
    printed_page_start: int,
    printed_page_end: int | None = None,
    use_pdf_page_numbers: bool = False,
) -> str:
    """Render calibrated pages of an ingested PDF (especially scanned textbooks like Casella & Berger) to PNGs for visual inspection."""
    with connect() as con:
        res = render_source_pages(
            con,
            source_id=source_id,
            printed_page_start=printed_page_start,
            printed_page_end=printed_page_end,
            use_pdf_page_numbers=use_pdf_page_numbers,
        )
    return _json_out(res)


@mcp.tool()
def save_transcribed_chunk(
    source_id: str,
    printed_page: int,
    chunk_type: str,
    content_md: str,
    label_number: str = "",
    chapter: str = "",
    section: str = "",
) -> str:
    """Cache a verified Markdown+LaTeX transcription of a scanned textbook theorem/definition/exercise into FTS5."""
    with connect() as con:
        res = cache_transcribed_chunk(
            con,
            source_id=source_id,
            printed_page=printed_page,
            chunk_type=chunk_type,
            content_md=content_md,
            label_number=label_number,
            chapter=chapter,
            section=section,
        )
    return _json_out(res)


@mcp.tool()
def ingest_source_pdf(
    source_id: str,
    pdf_path: str,
    title: str,
    authors: str = "",
    year: int | None = None,
    page_offset: int | None = None,
    academic_level: str = "honors",
    role_notes: str = "",
) -> str:
    """Ingest a local PDF into ~/LearningsData/library/ with calibrated printed-page offset and FTS5 indexing."""
    with connect() as con:
        res = ingest_pdf(
            con,
            source_id=source_id,
            pdf_path=Path(pdf_path),
            title=title,
            authors=authors,
            year=year,
            page_offset=page_offset,
            academic_level=academic_level,
            role_notes=role_notes,
        )
    return _json_out(res)


@mcp.tool()
def save_session_checkpoint(
    session_id: str,
    checkpoint_data: dict[str, Any],
    status: str = "checkpointed",
    export_git_snapshot: bool = True,
) -> str:
    """Persist a compact <1.5 KB session checkpoint in SQLite and export deterministic YAML mastery snapshot."""
    with connect() as con:
        res = checkpoint_session(
            con,
            session_id=session_id,
            checkpoint_data=checkpoint_data,
            status=status,
            export_git_snapshot=export_git_snapshot,
        )
    return _json_out(res)


@mcp.tool()
def build_paper_path(
    paper_slug: str,
    title: str,
    required_concepts: list[str],
    authors: str = "",
    pdf_path: str | None = None,
    page_offset: int | None = None,
    notes: str = "",
) -> str:
    """Ingest an optional research paper PDF, audit prerequisite mastery gaps, and generate a topologically ordered learning path."""
    if pdf_path and not Path(pdf_path).expanduser().resolve().is_file():
        raise FileNotFoundError(f"Source PDF not found: {pdf_path}")
    with connect() as con:
        sync_graph_to_db(con)
        path_info = create_paper_learning_path(
            con,
            paper_slug=paper_slug,
            title=title,
            required_concepts=required_concepts,
            authors=authors,
            notes=notes,
        )
    ingested = None
    if pdf_path:
        slug_clean = str(path_info["paper_course_id"]).removeprefix("paper-")
        with connect() as con2:
            ingested = ingest_pdf(
                con2,
                source_id=f"paper-{slug_clean}",
                pdf_path=Path(pdf_path),
                title=title,
                authors=authors,
                page_offset=page_offset,
                academic_level="research",
                role_notes=notes,
            )
    return _json_out(path_info | ({"ingested_pdf": ingested} if ingested else {}))


@mcp.tool()
def manual_mastery_override(
    concept_id: str,
    academic_level: str,
    new_mastery: int,
    reason: str,
) -> str:
    """Allow the student to explicitly correct an inaccurate mastery record (`is_user_override=1`)."""
    with connect() as con:
        res = override_mastery(con, concept_id, academic_level, new_mastery, reason)
        export_mastery_snapshot(con)
    return _json_out(res)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
