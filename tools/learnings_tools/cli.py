"""CLI interface (`learnings`) for graph validation, ingestion, review queues, maps, and audits."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .db import connect
from .fsrs_fire import build_daily_queue
from .graph import (
    academic_discovery,
    compare_benchmark,
    compute_outer_fringe,
    create_paper_learning_path,
    generate_mermaid_map,
    sync_graph_to_db,
)
from .ingest import ingest_pdf, search_sources
from .installer import initialize_workspace, install_into_agents
from .mastery import export_mastery_snapshot, override_mastery, render_ascii_skill_map


def cmd_sync(_args: argparse.Namespace) -> None:
    with connect() as con:
        stats = sync_graph_to_db(con)
        for view in ("global", "personal-progress"):
            generate_mermaid_map(con, view=view, render_pdf=False)
        snap = export_mastery_snapshot(con)
    print(json.dumps(stats | {"snapshot": str(snap)}, indent=2))


def cmd_status(_args: argparse.Namespace) -> None:
    with connect() as con:
        sync_graph_to_db(con)
        rows = con.execute(
            """
            SELECT sm.*, c.title
            FROM student_mastery sm
            JOIN concepts c ON c.concept_id = sm.concept_id
            WHERE sm.current_mastery > 0 OR sm.status = 'active'
            ORDER BY sm.status = 'active' DESC, sm.current_mastery DESC, c.title
            """
        ).fetchall()
        print(render_ascii_skill_map("Learnings — Tracked Mastery", [dict(r) for r in rows]))
        fringe = compute_outer_fringe(con)[:8]
        if fringe:
            print("\nReady to Learn Next (KST Outer Fringe):")
            for f in fringe:
                print(
                    f"  - {f['concept_id']} ({f['title']}) [{f['target_level']}] "
                    f"— unlocks {f['unlocks_count']} downstream concept(s)"
                )


def cmd_review(args: argparse.Namespace) -> None:
    with connect() as con:
        plan = build_daily_queue(con, available_minutes=args.minutes, sync_nextup=args.nextup)
    print(json.dumps(plan, indent=2))


def cmd_ingest(args: argparse.Namespace) -> None:
    with connect() as con:
        res = ingest_pdf(
            con,
            source_id=args.source_id,
            pdf_path=Path(args.path),
            title=args.title,
            authors=args.authors,
            year=args.year,
            page_offset=args.offset,
            academic_level=args.level,
            role_notes=args.notes,
        )
    print(json.dumps(res, indent=2))


def cmd_search(args: argparse.Namespace) -> None:
    with connect() as con:
        res = search_sources(con, query=args.query, exact_label=args.label, top_k=args.top_k)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def cmd_map(args: argparse.Namespace) -> None:
    with connect() as con:
        sync_graph_to_db(con)
        res = generate_mermaid_map(con, view=args.view, target=args.target, render_pdf=args.pdf)
    for k, v in res.items():
        print(f"{k}: {v}")


def cmd_benchmark(args: argparse.Namespace) -> None:
    with connect() as con:
        sync_graph_to_db(con)
        res = compare_benchmark(con, benchmark_id=args.id)
    print(json.dumps(res, indent=2))


def cmd_override(args: argparse.Namespace) -> None:
    with connect() as con:
        res = override_mastery(con, args.concept_id, args.level, args.mastery, args.reason)
        export_mastery_snapshot(con)
    print(json.dumps(res, indent=2))


def cmd_export(_args: argparse.Namespace) -> None:
    with connect() as con:
        snap = export_mastery_snapshot(con)
    print(snap)


def cmd_init(args: argparse.Namespace) -> None:
    res = initialize_workspace(force_profile=args.force_profile)
    print(json.dumps(res, indent=2))


def cmd_install_agents(args: argparse.Namespace) -> None:
    init_res = initialize_workspace(force_profile=False) if not args.dry_run else {"skipped_init": True}
    inst_res = install_into_agents(dry_run=args.dry_run, include_socratic_tutor=not args.skip_socratic_tutor)
    print(json.dumps({"workspace": init_res, "agents": inst_res}, indent=2))


def cmd_discover(args: argparse.Namespace) -> None:
    with connect() as con:
        sync_graph_to_db(con)
        res = academic_discovery(con, days=args.days)
    print(json.dumps(res, indent=2))


def cmd_paper_path(args: argparse.Namespace) -> None:
    if args.pdf and not Path(args.pdf).expanduser().resolve().is_file():
        raise FileNotFoundError(f"Source PDF not found: {args.pdf}")
    with connect() as con:
        sync_graph_to_db(con)
        res = create_paper_learning_path(
            con,
            paper_slug=args.slug,
            title=args.title,
            required_concepts=[c.strip() for c in args.concepts.split(",") if c.strip()],
            authors=args.authors,
            notes=args.notes,
        )
    if args.pdf:
        slug_clean = str(res["paper_course_id"]).removeprefix("paper-")
        with connect() as con2:
            ing = ingest_pdf(
                con2,
                source_id=f"paper-{slug_clean}",
                pdf_path=Path(args.pdf),
                title=args.title,
                authors=args.authors,
                page_offset=args.offset,
                academic_level="research",
                role_notes=args.notes,
            )
        res["ingested_pdf"] = ing
    print(json.dumps(res, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(prog="learnings", description="Learnings personal mastery & curriculum CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_sync = sub.add_parser("sync", help="Validate subjects/ and curricula/, sync SQLite, regenerate .mmd maps")
    s_sync.set_defaults(func=cmd_sync)

    s_stat = sub.add_parser("status", help="Show tracked mastery ASCII map and KST Outer Fringe")
    s_stat.set_defaults(func=cmd_status)

    s_rev = sub.add_parser("review", help="Build prioritized FSRS-6 + FIRe review & study session")
    s_rev.add_argument("--minutes", type=int, default=45)
    s_rev.add_argument("--nextup", action="store_true", help="Push 1 grouped block to nextup")
    s_rev.set_defaults(func=cmd_review)

    s_ing = sub.add_parser("ingest", help="Ingest a PDF textbook/notes with printed-page offset calibration")
    s_ing.add_argument("--source-id", required=True)
    s_ing.add_argument("--path", required=True)
    s_ing.add_argument("--title", required=True)
    s_ing.add_argument("--authors", default="")
    s_ing.add_argument("--year", type=int, default=None)
    s_ing.add_argument("--offset", type=int, default=None, help="pdf_page - printed_page")
    s_ing.add_argument("--level", default="honors")
    s_ing.add_argument("--notes", default="")
    s_ing.set_defaults(func=cmd_ingest)

    s_srch = sub.add_parser("search", help="Search ingested textbooks via FTS5 Math-IR")
    s_srch.add_argument("query", nargs="?", default="")
    s_srch.add_argument("--label", default=None, help="Exact theorem/remark label, e.g. 'Theorem 9.13'")
    s_srch.add_argument("--top-k", type=int, default=5)
    s_srch.set_defaults(func=cmd_search)

    s_map = sub.add_parser("map", help="Generate Mermaid map (.mmd and optional .pdf/.svg)")
    s_map.add_argument("--view", default="personal-progress", choices=["global", "subject", "course", "concept", "personal-progress"])
    s_map.add_argument("--target", default=None)
    s_map.add_argument("--pdf", action="store_true")
    s_map.set_defaults(func=cmd_map)

    s_bm = sub.add_parser("benchmark", help="Compare mastery against a university honors program benchmark")
    s_bm.add_argument("id", nargs="?", default="cmu-stat-ml-honors")
    s_bm.set_defaults(func=cmd_benchmark)

    s_ov = sub.add_parser("override", help="Manually override a mastery record")
    s_ov.add_argument("concept_id")
    s_ov.add_argument("mastery", type=int)
    s_ov.add_argument("--level", default="honors")
    s_ov.add_argument("--reason", required=True)
    s_ov.set_defaults(func=cmd_override)

    s_exp = sub.add_parser("export", help="Export state/mastery_snapshot.yaml")
    s_exp.set_defaults(func=cmd_export)

    s_init = sub.add_parser("init", help="Initialize local LearningsData directory, SQLite DB, and starter profile")
    s_init.add_argument("--force-profile", action="store_true")
    s_init.set_defaults(func=cmd_init)

    s_inst = sub.add_parser("install-agents", help="Register skills and MCP servers in Claude Code, Codex, Antigravity, and OpenCode")
    s_inst.add_argument("--dry-run", action="store_true")
    s_inst.add_argument("--skip-socratic-tutor", action="store_true")
    s_inst.set_defaults(func=cmd_install_agents)

    s_disc = sub.add_parser("discover", help="Show KST Outer Fringe, recurring misconceptions, neglected areas, and timeline")
    s_disc.add_argument("--days", type=int, default=90)
    s_disc.set_defaults(func=cmd_discover)

    s_pap = sub.add_parser("paper-path", help="Generate a prerequisite-gap learning path for a research paper")
    s_pap.add_argument("--slug", required=True)
    s_pap.add_argument("--title", required=True)
    s_pap.add_argument("--concepts", required=True, help="Comma-separated canonical concept_ids required by the paper")
    s_pap.add_argument("--authors", default="")
    s_pap.add_argument("--pdf", default=None)
    s_pap.add_argument("--offset", type=int, default=None)
    s_pap.add_argument("--notes", default="")
    s_pap.set_defaults(func=cmd_paper_path)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
