"""Knowledge graph loader, DAG cycle validator, KST Outer Fringe, benchmarks, and Mermaid generator."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from .config import ALL_EDGE_TYPES, DAG_EDGE_TYPES, LEVEL_RANK, repo_root
from .db import now_iso


class GraphValidationError(Exception):
    """Raised when canonical concept nodes or prerequisite DAG edges fail validation."""


def parse_frontmatter_md(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise GraphValidationError(f"{path}: missing YAML frontmatter block starting with '---'")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise GraphValidationError(f"{path}: unterminated YAML frontmatter block")
    meta = yaml.safe_load(text[4:end]) or {}
    body = text[end + 5 :].strip()
    return meta, body


def parse_problems_md(path: Path, course_id: str, unit_id: str) -> list[dict[str, Any]]:
    """Parse structured `### `problem_id` · Tier · Pool: `pool`` blocks from unit problems.md."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"^###\s+`([^`]+)`\s*·\s*([A-Za-z_]+)\s*·\s*Pool:\s*`([^`]+)`\s*$",
        re.MULTILINE,
    )
    matches = list(pattern.finditer(text))
    problems: list[dict[str, Any]] = []
    for idx, m in enumerate(matches):
        pid = m.group(1).strip()
        tier = m.group(2).strip().lower()
        pool = m.group(3).strip().lower()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[start:end].strip()

        concepts = re.findall(r"`([a-z0-9_]+\.[a-z0-9_]+\.[a-z0-9_]+)`", block.splitlines()[0] if block else "")
        ver_m = re.search(r"\*\*Verified:\*\*\s*`([^`]+)`", block)
        prompt_idx = block.find("**Prompt")
        prompt_md = block[prompt_idx:].strip() if prompt_idx != -1 else block

        problems.append(
            {
                "problem_id": pid,
                "course_id": course_id,
                "unit_id": unit_id,
                "tier": tier if tier in ("foundational", "intermediate", "advanced", "challenge", "exam") else "intermediate",
                "pool": pool if pool in ("practice", "diagnostic", "unseen_assessment") else "practice",
                "concepts": concepts,
                "verified_by": ver_m.group(1) if ver_m else None,
                "prompt_md": prompt_md,
            }
        )
    return problems


def sync_graph_to_db(con: sqlite3.Connection, root: Path | None = None) -> dict[str, Any]:
    """Validate all canonical subjects/**/*.md, courses, and problems, check DAG cycles, and sync to SQLite."""
    rroot = root or repo_root()
    subjects_dir = rroot / "subjects"
    schema_path = rroot / "schemas" / "concept.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8")) if schema_path.exists() else None

    raw_nodes: dict[str, dict[str, Any]] = {}
    alias_map: dict[str, str] = {}

    if subjects_dir.exists():
        for md_path in sorted(subjects_dir.rglob("*.md")):
            if md_path.name.lower() == "readme.md":
                continue
            meta, body = parse_frontmatter_md(md_path)
            if schema:
                try:
                    jsonschema.validate(instance=meta, schema=schema)
                except jsonschema.ValidationError as exc:
                    raise GraphValidationError(f"{md_path}: schema error: {exc.message}") from exc

            cid = meta["concept_id"]
            if cid in raw_nodes or cid in alias_map:
                raise GraphValidationError(f"Duplicate concept_id or alias collision: {cid} in {md_path}")
            for al in meta.get("aliases", []):
                if al in raw_nodes or al in alias_map:
                    raise GraphValidationError(f"Duplicate alias collision: {al} in {md_path}")
                alias_map[al] = cid

            raw_nodes[cid] = {
                "meta": meta,
                "body": body,
                "path": str(md_path.relative_to(rroot)),
                "hash": hashlib.sha256(md_path.read_bytes()).hexdigest()[:16],
            }

    def resolve(ref: str) -> str:
        if ref in raw_nodes:
            return ref
        if ref in alias_map:
            return alias_map[ref]
        raise GraphValidationError(f"Dangling edge target {ref!r} (not found in subjects/)")

    # Collect & validate all edges
    edges: list[tuple[str, str, str, float, str | None, int | None]] = []
    dag_adj: dict[str, dict[str, list[str]]] = {rel: {cid: [] for cid in raw_nodes} for rel in DAG_EDGE_TYPES}

    for cid, info in raw_nodes.items():
        edges_dict = info["meta"].get("edges") or {}
        for rel_type, items in edges_dict.items():
            if rel_type not in ALL_EDGE_TYPES:
                raise GraphValidationError(f"{cid}: unknown edge type {rel_type!r}")
            for item in items or []:
                tgt = resolve(item["target"])
                if tgt == cid:
                    raise GraphValidationError(f"{cid}: self-loop on {rel_type}")
                w = float(item.get("weight", 1.0))
                edges.append((cid, tgt, rel_type, w, item.get("min_level"), item.get("min_mastery")))
                if rel_type in DAG_EDGE_TYPES:
                    dag_adj[rel_type][cid].append(tgt)

    # Check strict acyclicity on requires, encompasses, and part_of
    for rel_type, adj in dag_adj.items():
        cycle = _find_cycle(adj)
        if cycle:
            raise GraphValidationError(f"Cycle detected in {rel_type!r} edges: {' -> '.join(cycle)}")

    # Upsert concepts & edges inside transaction
    ts = now_iso()
    for cid, info in raw_nodes.items():
        m = info["meta"]
        con.execute(
            """
            INSERT INTO concepts (
                concept_id, title, aliases_json, discipline, area, file_path,
                default_level, levels_json, dimensions_json, knowledge_json,
                summary_md, content_hash, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(concept_id) DO UPDATE SET
                title = excluded.title,
                aliases_json = excluded.aliases_json,
                discipline = excluded.discipline,
                area = excluded.area,
                file_path = excluded.file_path,
                default_level = excluded.default_level,
                levels_json = excluded.levels_json,
                dimensions_json = excluded.dimensions_json,
                knowledge_json = excluded.knowledge_json,
                summary_md = excluded.summary_md,
                content_hash = excluded.content_hash,
                updated_at = excluded.updated_at
            """,
            (
                cid,
                m["title"],
                json.dumps(m.get("aliases", [])),
                m["discipline"],
                m["area"],
                info["path"],
                m["default_target_level"],
                json.dumps(m["levels_available"]),
                json.dumps(m.get("dimensions_relevant", ["conceptual", "computational", "derivation", "proof"])),
                json.dumps(m.get("knowledge_types", ["definition", "derivation", "proof", "computational"])),
                info["body"],
                info["hash"],
                ts,
            ),
        )

    con.execute("DELETE FROM concept_aliases")
    for al, cid in alias_map.items():
        con.execute("INSERT INTO concept_aliases (alias, concept_id) VALUES (?, ?)", (al, cid))

    con.execute("DELETE FROM concept_edges")
    for src, tgt, rel, w, min_lvl, min_m in edges:
        con.execute(
            """
            INSERT OR REPLACE INTO concept_edges (source_id, target_id, rel_type, weight, min_level, min_mastery)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (src, tgt, rel, w, min_lvl, min_m),
        )

    # Sync unit problem banks (preserving times_presented and first_seen_at!)
    prob_count = 0
    seen_problem_files: dict[str, Path] = {}
    curr_dir = rroot / "curricula"
    if curr_dir.exists():
        course_dirs = [d for d in sorted(curr_dir.iterdir()) if (d / "course.yaml").exists()]
        papers_dir = curr_dir / "papers"
        if papers_dir.is_dir():
            course_dirs.extend(d for d in sorted(papers_dir.iterdir()) if (d / "course.yaml").exists())
        for cdir in course_dirs:
            cyaml = cdir / "course.yaml"
            try:
                cdata = yaml.safe_load(cyaml.read_text(encoding="utf-8"))
            except yaml.YAMLError as exc:
                raise GraphValidationError(f"Invalid YAML in {cyaml}: {exc}") from exc
            if not isinstance(cdata, dict) or not cdata.get("course_id"):
                raise GraphValidationError(f"Invalid course spec in {cyaml}: missing course_id")
            cid_course = str(cdata["course_id"])
            units_dir = cdir / "units"
            if not units_dir.exists():
                continue
            for udir in sorted(units_dir.iterdir()):
                uyaml = udir / "unit.yaml"
                pfile = udir / "problems.md"
                if not pfile.exists():
                    continue
                uid = yaml.safe_load(uyaml.read_text(encoding="utf-8"))["unit_id"] if uyaml.exists() else udir.name
                for p in parse_problems_md(pfile, cid_course, uid):
                    pid = p["problem_id"]
                    if pid in seen_problem_files:
                        raise GraphValidationError(
                            f"Duplicate problem_id {pid!r} defined in {pfile} and {seen_problem_files[pid]}"
                        )
                    seen_problem_files[pid] = pfile
                    prob_count += 1
                    con.execute(
                        """
                        INSERT INTO problems (
                            problem_id, course_id, unit_id, tier, pool, concepts_json, prompt_md, verified_by
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(problem_id) DO UPDATE SET
                            course_id = excluded.course_id,
                            unit_id = excluded.unit_id,
                            tier = excluded.tier,
                            pool = excluded.pool,
                            concepts_json = excluded.concepts_json,
                            prompt_md = excluded.prompt_md,
                            verified_by = excluded.verified_by
                        """,
                        (
                            p["problem_id"],
                            p["course_id"],
                            p["unit_id"],
                            p["tier"],
                            p["pool"],
                            json.dumps([resolve(c) for c in p["concepts"] if (c in raw_nodes or c in alias_map)]),
                            p["prompt_md"],
                            p["verified_by"],
                        ),
                    )

    return {"concepts": len(raw_nodes), "edges": len(edges), "problems": prob_count}


def _find_cycle(adj: dict[str, list[str]]) -> list[str] | None:
    color: dict[str, int] = {u: 0 for u in adj}  # 0=unvisited, 1=visiting, 2=done
    parent: dict[str, str | None] = {u: None for u in adj}

    def dfs(u: str) -> list[str] | None:
        color[u] = 1
        for v in adj.get(u, []):
            if color[v] == 1:
                path = [v, u]
                cur = u
                while parent[cur] is not None and parent[cur] != v:
                    cur = parent[cur]  # type: ignore[assignment]
                    path.append(cur)
                path.append(v)
                path.reverse()
                return path
            if color[v] == 0:
                parent[v] = u
                res = dfs(v)
                if res:
                    return res
        color[u] = 2
        return None

    for node in adj:
        if color[node] == 0:
            cyc = dfs(node)
            if cyc:
                return cyc
    return None


def best_mastery_at_or_above(con: sqlite3.Connection, concept_id: str, min_level: str | None) -> tuple[int, float]:
    """Return highest (current_mastery, confidence) achieved at academic_level >= min_level."""
    req_rank = LEVEL_RANK.get(min_level or "undergraduate", 2)
    rows = con.execute(
        "SELECT academic_level, current_mastery, confidence FROM student_mastery WHERE concept_id = ?",
        (concept_id,),
    ).fetchall()
    best_m = 0
    best_c = 0.0
    for r in rows:
        if LEVEL_RANK.get(r["academic_level"], 0) >= req_rank:
            m_val = int(r["current_mastery"])
            c_val = float(r["confidence"])
            if (m_val, c_val) > (best_m, best_c):
                best_m = m_val
                best_c = c_val
    return best_m, best_c


def compute_outer_fringe(con: sqlite3.Connection, discipline: str | None = None) -> list[dict[str, Any]]:
    """Knowledge Space Theory (KST) Outer Fringe: unmastered concepts whose hard `requires` are all satisfied."""
    concepts = con.execute(
        "SELECT * FROM concepts WHERE (? IS NULL OR discipline = ?) ORDER BY discipline, area, concept_id",
        (discipline, discipline),
    ).fetchall()

    fringe: list[dict[str, Any]] = []
    for c in concepts:
        cid = c["concept_id"]
        tgt_lvl = c["default_level"]
        cur_m, cur_conf = best_mastery_at_or_above(con, cid, tgt_lvl)
        if cur_m >= 4:
            continue

        reqs = con.execute(
            "SELECT target_id, min_level, min_mastery FROM concept_edges WHERE source_id = ? AND rel_type = 'requires'",
            (cid,),
        ).fetchall()

        all_met = True
        weak_prereqs: list[str] = []
        for req in reqs:
            pm, pconf = best_mastery_at_or_above(con, req["target_id"], req["min_level"] or "undergraduate")
            needed = int(req["min_mastery"] or 3)
            if pm < needed:
                all_met = False
                break
            if pconf < 0.5:
                weak_prereqs.append(req["target_id"])

        if all_met:
            unlocks = con.execute(
                "SELECT COUNT(*) AS n FROM concept_edges WHERE target_id = ? AND rel_type = 'requires'",
                (cid,),
            ).fetchone()["n"]
            fringe.append(
                {
                    "concept_id": cid,
                    "title": c["title"],
                    "discipline": c["discipline"],
                    "area": c["area"],
                    "target_level": tgt_lvl,
                    "current_mastery": cur_m,
                    "confidence": cur_conf,
                    "unlocks_count": int(unlocks),
                    "low_confidence_prereqs": weak_prereqs,
                }
            )

    fringe.sort(key=lambda x: (-x["unlocks_count"], x["discipline"], x["concept_id"]))
    return fringe


def prerequisite_gaps_for_target(con: sqlite3.Connection, target_concept_id: str) -> list[dict[str, Any]]:
    """Walk transitive `requires` closure for a target concept and list missing or low-confidence prerequisites."""
    visited: set[str] = set()
    gaps: list[dict[str, Any]] = []
    queue: list[tuple[str, str, int, int]] = [(target_concept_id, "honors", 4, 0)]

    while queue:
        cid, min_lvl, min_m, depth = queue.pop(0)
        reqs = con.execute(
            """
            SELECT e.target_id, e.min_level, e.min_mastery, c.title
            FROM concept_edges e
            JOIN concepts c ON c.concept_id = e.target_id
            WHERE e.source_id = ? AND e.rel_type = 'requires'
            """,
            (cid,),
        ).fetchall()
        for r in reqs:
            tid = r["target_id"]
            rlvl = r["min_level"] or "undergraduate"
            rm = int(r["min_mastery"] or 3)
            actual_m, conf = best_mastery_at_or_above(con, tid, rlvl)
            if actual_m < rm or conf < 0.5:
                gaps.append(
                    {
                        "concept_id": tid,
                        "title": r["title"],
                        "required_for": cid,
                        "depth": depth + 1,
                        "required_level": rlvl,
                        "required_mastery": rm,
                        "actual_mastery": actual_m,
                        "confidence": conf,
                        "gap_kind": "unmastered" if actual_m < rm else "unverified_prior_low_confidence",
                    }
                )
            if tid not in visited:
                visited.add(tid)
                queue.append((tid, rlvl, rm, depth + 1))

    gaps.sort(key=lambda g: (-g["depth"], g["actual_mastery"]))
    return gaps


def compare_benchmark(con: sqlite3.Connection, benchmark_id: str, root: Path | None = None) -> dict[str, Any]:
    """Compare student mastery against a university honors degree benchmark YAML."""
    rroot = root or repo_root()
    bpath = rroot / "benchmarks" / f"{benchmark_id}.yaml"
    if not bpath.exists():
        raise FileNotFoundError(f"Benchmark not found: {bpath}")
    bdata = yaml.safe_load(bpath.read_text(encoding="utf-8"))

    results = []
    proficient = 0
    prior_unverified = 0
    unexplored = 0

    for req in bdata.get("requirements", []):
        cid = req["concept_id"]
        lvl = req.get("level", "honors")
        min_m = int(req.get("min_mastery", 4))
        actual_m, conf = best_mastery_at_or_above(con, cid, lvl)
        any_m, _ = best_mastery_at_or_above(con, cid, "survey")

        if actual_m >= min_m and conf >= 0.6:
            state = "demonstrated_proficiency"
            proficient += 1
        elif actual_m >= 3 or any_m >= 3:
            state = "prior_exposure_needs_honors_verification"
            prior_unverified += 1
        else:
            state = "unexplored_gap"
            unexplored += 1

        results.append(
            {
                "benchmark_course": req.get("benchmark_course"),
                "concept_id": cid,
                "required_level": lvl,
                "required_mastery": min_m,
                "actual_mastery": actual_m,
                "confidence": conf,
                "status": state,
            }
        )

    return {
        "benchmark_id": benchmark_id,
        "title": bdata.get("title"),
        "institution": bdata.get("institution"),
        "summary": {
            "total_core_areas": len(results),
            "demonstrated_proficiency": proficient,
            "prior_exposure_needs_verification": prior_unverified,
            "unexplored_gaps": unexplored,
        },
        "items": results,
    }


def _mmd_id(concept_id: str) -> str:
    return "n_" + re.sub(r"[^a-zA-Z0-9_]", "_", concept_id)


def _quote_label(text: str) -> str:
    clean = text.replace('"', "'").replace("\n", " ")
    return f'"{clean}"'


def generate_mermaid_map(
    con: sqlite3.Connection,
    view: str = "personal-progress",
    target: str | None = None,
    render_pdf: bool = False,
) -> dict[str, Any]:
    """Compile bounded, syntax-safe Mermaid diagrams from live SQLite graph + student mastery."""
    rroot = repo_root()
    maps_dir = rroot / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)

    outer_set = {f["concept_id"] for f in compute_outer_fringe(con)}
    due_set = {
        r["concept_id"]
        for r in con.execute(
            "SELECT DISTINCT concept_id FROM fsrs_schedules WHERE due_at <= ?", (now_iso(),)
        ).fetchall()
    }

    if view == "global":
        out_file = maps_dir / "global.mmd"
        mmd = _build_global_mmd(con)
    elif view == "subject":
        disc = target or "mathematics"
        out_file = maps_dir / f"{disc}.mmd"
        rows = con.execute(
            "SELECT * FROM concepts WHERE discipline = ? OR area = ? ORDER BY area, concept_id LIMIT 42",
            (disc, disc),
        ).fetchall()
        mmd = _build_concept_subgraph_mmd(con, rows, outer_set, due_set, direction="TD")
    elif view == "concept":
        if not target:
            raise ValueError("target concept_id required for view='concept'")
        out_file = maps_dir / f"concept-{target.replace('.', '-')}.mmd"
        rows = con.execute(
            """
            SELECT * FROM concepts
            WHERE concept_id = ?
               OR concept_id IN (SELECT target_id FROM concept_edges WHERE source_id = ?)
               OR concept_id IN (SELECT source_id FROM concept_edges WHERE target_id = ?)
            LIMIT 35
            """,
            (target, target, target),
        ).fetchall()
        mmd = _build_concept_subgraph_mmd(con, rows, outer_set, due_set, direction="LR")
    elif view == "course":
        cid = target or "stat-ml-honors"
        out_file = rroot / "curricula" / cid / "map.mmd"
        mmd = _build_course_mmd(con, rroot, cid)
    else:
        out_file = maps_dir / "personal-progress.mmd"
        rows = con.execute("SELECT * FROM concepts ORDER BY discipline, area, concept_id LIMIT 45").fetchall()
        mmd = _build_concept_subgraph_mmd(con, rows, outer_set, due_set, direction="LR")

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(mmd, encoding="utf-8")

    rendered: dict[str, str] = {"mmd": str(out_file)}
    if render_pdf:
        rendered.update(render_mmd_with_cli(out_file))
    return rendered


def _build_global_mmd(con: sqlite3.Connection) -> str:
    areas = con.execute(
        "SELECT DISTINCT discipline, area FROM concepts ORDER BY discipline, area"
    ).fetchall()
    lines = ["flowchart LR"]
    by_disc: dict[str, list[str]] = {}
    for r in areas:
        by_disc.setdefault(r["discipline"], []).append(r["area"])

    for disc, alist in by_disc.items():
        sg_id = "sg_" + re.sub(r"[^a-zA-Z0-9_]", "_", disc)
        lines.append(f'    subgraph {sg_id}[{_quote_label(disc.replace("_", " ").title())}]')
        for a in alist:
            nid = _mmd_id(f"{disc}.{a}")
            cnt = con.execute(
                "SELECT COUNT(*) AS n FROM concepts WHERE discipline = ? AND area = ?", (disc, a)
            ).fetchone()["n"]
            lines.append(f'        {nid}[{_quote_label(f"{a.replace(chr(95), chr(32)).title()} ({cnt})")}]')
        lines.append("    end")

    area_edges = con.execute(
        """
        SELECT DISTINCT c1.discipline AS d1, c1.area AS a1, c2.discipline AS d2, c2.area AS a2, e.rel_type
        FROM concept_edges e
        JOIN concepts c1 ON c1.concept_id = e.source_id
        JOIN concepts c2 ON c2.concept_id = e.target_id
        WHERE e.rel_type IN ('requires', 'applied_in')
          AND (c1.discipline != c2.discipline OR c1.area != c2.area)
        """
    ).fetchall()
    seen_area_arrows: set[tuple[str, str]] = set()
    for e in area_edges:
        # In `requires`, source requires target -> arrow flows prerequisite (target) --> dependent (source).
        # In `applied_in`, source is applied in target -> arrow flows source --> target.
        if e["rel_type"] == "requires":
            u = _mmd_id(f"{e['d2']}.{e['a2']}")
            v = _mmd_id(f"{e['d1']}.{e['a1']}")
        else:
            u = _mmd_id(f"{e['d1']}.{e['a1']}")
            v = _mmd_id(f"{e['d2']}.{e['a2']}")
        if (u, v) not in seen_area_arrows:
            seen_area_arrows.add((u, v))
            lines.append(f"    {u} --> {v}")
    return "\n".join(lines) + "\n"


def _build_concept_subgraph_mmd(
    con: sqlite3.Connection,
    rows: list[sqlite3.Row],
    outer_set: set[str],
    due_set: set[str],
    direction: str = "TD",
) -> str:
    lines = [
        f"flowchart {direction}",
        "    classDef mastered fill:#d4edda,stroke:#1e7e34,color:#111,stroke-width:2px",
        "    classDef active fill:#cce5ff,stroke:#0056b3,color:#111,stroke-width:2px",
        "    classDef prior fill:#fff3cd,stroke:#b8860b,color:#111,stroke-width:1.5px",
        "    classDef due fill:#ffeeba,stroke:#d39e00,color:#111,stroke-width:2px",
        "    classDef fringe fill:#e2d9f3,stroke:#5a32a3,color:#111,stroke-width:2px",
        "    classDef unexplored fill:#f4f4f2,stroke:#999,color:#555",
    ]
    node_ids = {r["concept_id"] for r in rows}
    for r in rows:
        cid = r["concept_id"]
        nid = _mmd_id(cid)
        lvl = r["default_level"]
        m, conf = best_mastery_at_or_above(con, cid, lvl)
        any_m, any_conf = best_mastery_at_or_above(con, cid, "survey")

        if cid in due_set:
            cls = "due"
            badge = f"{m}/5 DUE"
        elif m >= 4 and conf >= 0.6:
            cls = "mastered"
            badge = f"{lvl[:3]}:{m}/5"
        elif m >= 1 and conf >= 0.6:
            cls = "active"
            badge = f"{lvl[:3]}:{m}/5"
        elif any_m >= 3:
            cls = "prior"
            badge = f"prior:{any_m}/5"
        elif cid in outer_set:
            cls = "fringe"
            badge = "ready"
        else:
            cls = "unexplored"
            badge = lvl[:3]

        title_txt = r["title"]
        lines.append(f"    {nid}[{_quote_label(f'{title_txt} ({badge})')}]:::{cls}")

    if node_ids:
        placeholders = ",".join("?" for _ in node_ids)
        params = list(node_ids) + list(node_ids)
        edges = con.execute(
            f"""
            SELECT source_id, target_id, rel_type
            FROM concept_edges
            WHERE source_id IN ({placeholders}) AND target_id IN ({placeholders})
              AND rel_type IN ('requires', 'recommended', 'applied_in', 'special_case_of')
            """,
            params,
        ).fetchall()
        for e in edges:
            src = _mmd_id(e["source_id"])
            tgt = _mmd_id(e["target_id"])
            rel = e["rel_type"]
            if rel == "requires":
                lines.append(f"    {tgt} ==> {src}")
            elif rel == "recommended":
                lines.append(f"    {tgt} -.-> {src}")
            elif rel == "applied_in":
                lines.append(f"    {src} --> {tgt}")
            elif rel == "special_case_of":
                lines.append(f'    {src} -. "special case" .-> {tgt}')
    return "\n".join(lines) + "\n"


def resolve_course_dir(rroot: Path, course_id: str) -> Path | None:
    """Resolve an ordinary course (`curricula/<id>`) or paper learning path (`curricula/papers/<slug>`)."""
    direct = rroot / "curricula" / course_id
    if (direct / "course.yaml").is_file():
        return direct
    if course_id.startswith("paper-"):
        nested = rroot / "curricula" / "papers" / course_id.removeprefix("paper-")
        if (nested / "course.yaml").is_file():
            return nested
    nested_plain = rroot / "curricula" / "papers" / course_id
    if (nested_plain / "course.yaml").is_file():
        return nested_plain
    return None


def _build_course_mmd(con: sqlite3.Connection, rroot: Path, course_id: str) -> str:
    cdir = resolve_course_dir(rroot, course_id)
    cpath = (cdir / "course.yaml") if cdir else (rroot / "curricula" / course_id / "course.yaml")
    if not cpath.exists():
        raise FileNotFoundError(f"Course not found: {cpath}")
    cdata = yaml.safe_load(cpath.read_text(encoding="utf-8"))
    lines = ["flowchart TD"]
    prev_uid = None
    for idx, u in enumerate(cdata.get("units", [])):
        uid = "u_" + re.sub(r"[^a-zA-Z0-9_]", "_", u["id"])
        utitle = u["title"]
        lines.append(f"    {uid}[{_quote_label(f'{idx:02d}. {utitle}')}]")
        if prev_uid:
            lines.append(f"    {prev_uid} --> {uid}")
        prev_uid = uid
    return "\n".join(lines) + "\n"


def render_mmd_with_cli(mmd_path: Path) -> dict[str, str]:
    """Render .mmd to .pdf and .svg via mmdc, locating mmdc and Chrome/Chromium portably."""
    mmdc = shutil.which("mmdc")
    if not mmdc:
        nvm_candidates = sorted(Path.home().glob(".nvm/versions/node/*/bin/mmdc"), reverse=True)
        for cand in [*nvm_candidates, Path("/opt/homebrew/bin/mmdc"), Path("/usr/local/bin/mmdc")]:
            if cand.is_file():
                mmdc = str(cand)
                break
    if not mmdc or not Path(mmdc).exists():
        return {"render_warning": "mmdc not installed (install @mermaid-js/mermaid-cli for PDF/SVG export)"}

    env = dict(os.environ)
    if "PUPPETEER_EXECUTABLE_PATH" not in env:
        browser_candidates = [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ]
        for bname in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            found_b = shutil.which(bname)
            if found_b:
                browser_candidates.append(Path(found_b))
        for bc in browser_candidates:
            if bc.exists():
                env["PUPPETEER_EXECUTABLE_PATH"] = str(bc)
                break

    pdf_out = mmd_path.with_suffix(".pdf")
    svg_out = mmd_path.with_suffix(".svg")
    res: dict[str, str] = {}
    for out in (pdf_out, svg_out):
        proc = subprocess.run(
            [mmdc, "-q", "-i", str(mmd_path), "-o", str(out), "-b", "white"],
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        if proc.returncode == 0 and out.exists():
            res[out.suffix.lstrip(".")] = str(out)
        else:
            res[f"{out.suffix.lstrip('.')}_error"] = proc.stderr.strip()[:240]
    return res


def topological_order_concepts(con: sqlite3.Connection, concept_ids: list[str]) -> list[str]:
    """Order a set of concept_ids so prerequisites (`requires`) appear before dependents."""
    unique = list(dict.fromkeys(concept_ids))
    node_set = set(unique)
    in_deg: dict[str, int] = {u: 0 for u in unique}
    dependents: dict[str, list[str]] = {u: [] for u in unique}

    if node_set:
        ph = ",".join("?" for _ in node_set)
        rows = con.execute(
            f"""
            SELECT source_id, target_id FROM concept_edges
            WHERE rel_type = 'requires' AND source_id IN ({ph}) AND target_id IN ({ph})
            """,
            list(node_set) + list(node_set),
        ).fetchall()
        for r in rows:
            # source_id requires target_id -> target_id must precede source_id
            dependents[r["target_id"]].append(r["source_id"])
            in_deg[r["source_id"]] += 1

    ready = sorted([u for u, d in in_deg.items() if d == 0])
    ordered: list[str] = []
    while ready:
        u = ready.pop(0)
        ordered.append(u)
        for v in sorted(dependents[u]):
            in_deg[v] -= 1
            if in_deg[v] == 0:
                ready.append(v)
                ready.sort()

    for rem in unique:
        if rem not in ordered:
            ordered.append(rem)
    return ordered


def create_paper_learning_path(
    con: sqlite3.Connection,
    *,
    paper_slug: str,
    title: str,
    required_concepts: list[str],
    authors: str = "",
    notes: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    """Build a targeted prerequisite-gap learning path for reading and reproducing a research paper."""
    rroot = root or repo_root()
    slug = re.sub(r"[^a-z0-9-]+", "-", paper_slug.lower()).strip("-")
    if not slug:
        raise ValueError("Invalid paper_slug")

    resolved_targets: list[str] = []
    for raw in required_concepts:
        row = con.execute("SELECT concept_id FROM concepts WHERE concept_id = ?", (raw,)).fetchone()
        if row:
            resolved_targets.append(row["concept_id"])
            continue
        al = con.execute("SELECT concept_id FROM concept_aliases WHERE alias = ?", (raw,)).fetchone()
        if al:
            resolved_targets.append(al["concept_id"])
        else:
            raise ValueError(f"Unknown concept_id in required_concepts: {raw!r}")

    gap_map: dict[str, dict[str, Any]] = {}
    for tgt in resolved_targets:
        tm, tconf = best_mastery_at_or_above(con, tgt, "honors")
        if tm < 4 or tconf < 0.5:
            trow = con.execute("SELECT title FROM concepts WHERE concept_id = ?", (tgt,)).fetchone()
            gap_map[tgt] = {
                "concept_id": tgt,
                "title": trow["title"] if trow else tgt,
                "actual_mastery": tm,
                "confidence": tconf,
                "gap_kind": "direct_paper_prerequisite",
            }
        for g in prerequisite_gaps_for_target(con, tgt):
            gap_map.setdefault(g["concept_id"], g)

    # Order the full `requires` closure before filtering out mastered intermediate nodes so transitive order is preserved
    closure_ids: list[str] = list(dict.fromkeys([*resolved_targets, *gap_map.keys()]))
    q_idx = 0
    while q_idx < len(closure_ids):
        cur_cid = closure_ids[q_idx]
        q_idx += 1
        for r in con.execute(
            "SELECT target_id FROM concept_edges WHERE source_id = ? AND rel_type = 'requires'",
            (cur_cid,),
        ).fetchall():
            if r["target_id"] not in closure_ids:
                closure_ids.append(r["target_id"])
    full_order = topological_order_concepts(con, closure_ids)
    ordered_ids = [cid for cid in full_order if cid in gap_map]
    units = []
    for idx, cid in enumerate(ordered_ids, 1):
        g = gap_map[cid]
        units.append(
            {
                "id": f"{idx:02d}-{cid.split('.')[-1].replace('_', '-')}",
                "title": f"{g['title']} ({g['gap_kind']})",
                "concept_id": cid,
                "status": "planned",
            }
        )
    units.append(
        {
            "id": f"{len(units) + 1:02d}-paper-synthesis-and-defense",
            "title": f"Paper Analysis, Assumption Critique & Reproduction: {title}",
            "status": "planned",
        }
    )

    pdir = rroot / "curricula" / "papers" / slug
    pdir.mkdir(parents=True, exist_ok=True)
    course_doc = {
        "course_id": f"paper-{slug}",
        "title": f"Paper Learning Path: {title}",
        "authors": authors,
        "academic_level": "research",
        "required_concepts": resolved_targets,
        "units": units,
        "completion_criteria": {
            "prerequisite_concepts_min_mastery": 4,
            "paper_assumption_defense": True,
            "core_derivation_or_reproduction": True,
        },
    }
    (pdir / "course.yaml").write_text(yaml.safe_dump(course_doc, sort_keys=False, allow_unicode=True), encoding="utf-8")

    guide_lines = [
        f"# Paper Learning Path: {title}",
        "",
        f"- **Authors:** {authors or 'Not specified'}",
        f"- **Target prerequisites audited:** {', '.join(f'`{c}`' for c in resolved_targets)}",
        f"- **Missing or low-confidence concepts identified:** {len(ordered_ids)}",
        "",
    ]
    if notes:
        guide_lines.extend(["## Context & Goal", notes, ""])
    guide_lines.append("## Ordered Prerequisite Sequence")
    for idx, cid in enumerate(ordered_ids, 1):
        g = gap_map[cid]
        guide_lines.append(
            f"{idx}. **{g['title']}** (`{cid}`) - current mastery `{g['actual_mastery']}/5` (confidence `{g['confidence']}`)"
        )
    guide_lines.extend(
        [
            f"{len(ordered_ids) + 1}. **Paper Reading, Theorem Unpacking & Assumption Defense** (`mode='research'`)",
            "",
        ]
    )
    (pdir / "guide.md").write_text("\n".join(guide_lines), encoding="utf-8")

    mmd_lines = ["flowchart TD"]
    prev = None
    for idx, u in enumerate(units):
        nid = f"pu_{idx}"
        mmd_lines.append(f"    {nid}[{_quote_label(u['title'])}]")
        if prev:
            mmd_lines.append(f"    {prev} --> {nid}")
        prev = nid
    (pdir / "map.mmd").write_text("\n".join(mmd_lines) + "\n", encoding="utf-8")

    return {
        "paper_course_id": f"paper-{slug}",
        "directory": str(pdir),
        "ordered_gap_concepts": ordered_ids,
        "total_steps": len(units),
    }


def academic_discovery(con: sqlite3.Connection, days: int = 90) -> dict[str, Any]:
    """Summarize ready next concepts, recurring mathematical struggles, neglected areas, and recent progress."""
    from datetime import datetime, timedelta, timezone

    cutoff = (datetime.now(timezone.utc).astimezone() - timedelta(days=days)).isoformat(timespec="seconds")

    fringe = compute_outer_fringe(con)[:10]

    struggles = con.execute(
        """
        SELECT m.concept_id, c.title, m.description, m.occurrences, m.status
        FROM misconceptions m
        JOIN concepts c ON c.concept_id = m.concept_id
        WHERE m.status != 'resolved'
        ORDER BY m.occurrences DESC, m.last_seen_at DESC
        LIMIT 10
        """
    ).fetchall()

    # Aggregate culprit prerequisites across problem_attempts
    culprit_counts: dict[str, int] = {}
    for row in con.execute("SELECT culprit_concepts FROM problem_attempts WHERE culprit_concepts != '[]'").fetchall():
        for cid in json.loads(row["culprit_concepts"] or "[]"):
            culprit_counts[cid] = culprit_counts.get(cid, 0) + 1
    top_culprits = [
        {"concept_id": cid, "occurrences": cnt}
        for cid, cnt in sorted(culprit_counts.items(), key=lambda kv: -kv[1])[:8]
    ]

    area_coverage = con.execute(
        """
        WITH per_concept AS (
            SELECT concept_id,
                   MAX(current_mastery) AS max_mastery,
                   MAX(last_studied_at) AS last_studied_at
            FROM student_mastery
            GROUP BY concept_id
        )
        SELECT c.discipline, c.area,
               COUNT(c.concept_id) AS total_concepts,
               SUM(CASE WHEN COALESCE(pc.max_mastery, 0) >= 4 THEN 1 ELSE 0 END) AS mastered_concepts,
               MAX(pc.last_studied_at) AS last_touched
        FROM concepts c
        LEFT JOIN per_concept pc ON pc.concept_id = c.concept_id
        GROUP BY c.discipline, c.area
        ORDER BY mastered_concepts ASC, last_touched ASC NULLS FIRST
        """
    ).fetchall()

    recent_evidence = con.execute(
        """
        SELECT e.created_at, e.concept_id, c.title, e.academic_level,
               e.old_mastery, e.new_mastery, e.rationale
        FROM evidence_log e
        JOIN concepts c ON c.concept_id = e.concept_id
        WHERE e.created_at >= ?
        ORDER BY e.created_at DESC
        LIMIT 25
        """,
        (cutoff,),
    ).fetchall()

    return {
        "window_days": days,
        "ready_to_learn_outer_fringe": fringe,
        "active_misconceptions": [dict(s) for s in struggles],
        "recurring_prerequisite_culprits": top_culprits,
        "area_coverage_and_neglected": [dict(a) for a in area_coverage],
        "recent_learning_timeline": [dict(r) for r in recent_evidence],
    }
