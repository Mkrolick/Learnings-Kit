"""Student mastery model, anti-inflation rules, vault quarantine, and session checkpoints."""
from __future__ import annotations

import json
import secrets
import sqlite3
from pathlib import Path
from typing import Any

import yaml

from .config import ACADEMIC_LEVELS, DIMENSIONS, repo_root
from .db import now_iso
from .fsrs_fire import grade_from_attempt, retrievability, parse_iso, update_schedule_with_fire
from datetime import datetime, timezone


def _mint_id(prefix: str) -> str:
    return f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def resolve_concept_id(con: sqlite3.Connection, raw_id: str) -> str:
    row = con.execute("SELECT concept_id FROM concepts WHERE concept_id = ?", (raw_id,)).fetchone()
    if row:
        return row["concept_id"]
    alias = con.execute("SELECT concept_id FROM concept_aliases WHERE alias = ?", (raw_id,)).fetchone()
    if alias:
        return alias["concept_id"]
    raise ValueError(f"Unknown concept_id or alias: {raw_id!r}")


def render_ascii_skill_map(topic_title: str, rows: list[dict[str, Any]]) -> str:
    """Render Jane Street Socratic Tutor compatible U+2588 / U+2591 skill map."""
    if not rows:
        return f"Topic: {topic_title} (no concept records yet)"
    total_possible = 5 * len(rows)
    total_earned = sum(int(r.get("current_mastery", 0)) for r in rows)
    pct = int(round(100 * total_earned / max(1, total_possible)))
    overall_filled = int(round(10 * total_earned / max(1, total_possible)))
    overall_bar = "\u2588" * overall_filled + "\u2591" * (10 - overall_filled)

    lines = [
        f"Topic: {topic_title:<36} overall: {overall_bar} {pct}%",
        "-" * 72,
    ]
    for r in rows:
        lvl = int(r.get("current_mastery", 0))
        filled = lvl * 2
        bar = "\u2588" * filled + "\u2591" * (10 - filled)
        title = str(r.get("title") or r.get("concept_id"))[:30]
        alvl = r.get("academic_level", "honors")
        tag = " * independent" if lvl >= 4 else (" <- active" if r.get("status") == "active" else "")
        lines.append(f"{title:<30} [{bar}]  {lvl}/5 ({alvl}){tag}")
    lines.append("-" * 72)
    return "\n".join(lines)


def record_attempt(
    con: sqlite3.Connection,
    *,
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
) -> dict[str, Any]:
    """Record a problem/check attempt and enforce deterministic anti-inflation mastery updates."""
    if outcome == "pending":
        raise ValueError(
            "outcome='pending' cannot finalize an attempt; submit a terminal outcome ('correct', 'partial', 'incorrect', or 'abandoned')."
        )
    if outcome not in ("correct", "partial", "incorrect", "abandoned"):
        raise ValueError(f"Invalid outcome {outcome!r}: expected 'correct', 'partial', 'incorrect', or 'abandoned'.")

    ts = now_iso()
    minted_attempt_id = _mint_id("att")

    prob = con.execute("SELECT problem_id FROM problems WHERE problem_id = ?", (problem_id,)).fetchone()
    if prob is None:
        # Register ad-hoc Socratic oral/board problem so foreign key & history stay complete
        con.execute(
            """
            INSERT INTO problems (problem_id, tier, pool, concepts_json, prompt_md, times_presented, first_seen_at)
            VALUES (?, 'intermediate', 'practice', ?, 'Ad-hoc Socratic check', 1, ?)
            """,
            (problem_id, json.dumps([e.get("concept_id") for e in concept_evaluations]), ts),
        )

    resolved_culprits = [resolve_concept_id(con, c) for c in (culprit_concepts or [])]

    # Close the matching open in-progress attempt on this problem (by explicit attempt_id, session_id, or sessionless open exam row)
    open_row = None
    if attempt_id:
        open_row = con.execute(
            """
            SELECT attempt_id FROM problem_attempts
            WHERE attempt_id = ? AND problem_id = ? AND status = 'in_progress'
            LIMIT 1
            """,
            (attempt_id, problem_id),
        ).fetchone()
    elif session_id:
        open_row = con.execute(
            """
            SELECT attempt_id FROM problem_attempts
            WHERE session_id = ? AND problem_id = ? AND status = 'in_progress'
            ORDER BY started_at DESC LIMIT 1
            """,
            (session_id, problem_id),
        ).fetchone()
    else:
        open_row = con.execute(
            """
            SELECT attempt_id FROM problem_attempts
            WHERE session_id IS NULL AND problem_id = ? AND status = 'in_progress'
            ORDER BY started_at DESC LIMIT 1
            """,
            (problem_id,),
        ).fetchone()

    final_attempt_id = open_row["attempt_id"] if open_row else (attempt_id or minted_attempt_id)
    if open_row:
        con.execute(
            """
            UPDATE problem_attempts
            SET status = 'completed', session_id = COALESCE(session_id, ?),
                assistance_level = ?, outcome = ?, score_fraction = ?,
                error_categories = ?, culprit_concepts = ?, board_archive_dir = ?,
                latex_transcript = ?, completed_at = ?
            WHERE attempt_id = ?
            """,
            (
                session_id,
                assistance_level,
                outcome,
                score_fraction,
                json.dumps(error_categories or []),
                json.dumps(resolved_culprits),
                board_archive_dir,
                latex_transcript,
                ts,
                final_attempt_id,
            ),
        )
    else:
        con.execute(
            """
            INSERT INTO problem_attempts (
                attempt_id, session_id, problem_id, mode, status, assistance_level,
                outcome, score_fraction, error_categories, culprit_concepts,
                board_archive_dir, latex_transcript, started_at, completed_at
            ) VALUES (?, ?, ?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                final_attempt_id,
                session_id,
                problem_id,
                mode,
                assistance_level,
                outcome,
                score_fraction,
                json.dumps(error_categories or []),
                json.dumps(resolved_culprits),
                board_archive_dir,
                latex_transcript,
                ts,
                ts,
            ),
        )
    attempt_id = final_attempt_id

    updates: list[dict[str, Any]] = []
    is_independent_win = outcome == "correct" and assistance_level in ("none", "clarification")
    is_assisted_win = outcome in ("correct", "partial") and not is_independent_win

    # Snapshot pre-attempt mastery rows and count attempt counters at most once per (concept_id, academic_level)
    pre_attempt_rows: dict[tuple[str, str], sqlite3.Row | None] = {}
    attempt_counters: dict[tuple[str, str], tuple[int, int, int, int]] = {}

    for ev in concept_evaluations:
        cid = resolve_concept_id(con, ev["concept_id"])
        alvl = ev.get("academic_level", "honors")
        if alvl not in ACADEMIC_LEVELS:
            raise ValueError(f"Invalid academic_level: {alvl}")
        ktype = ev.get("knowledge_type", "derivation")
        proposed_mastery = ev.get("proposed_mastery")
        dim_updates: dict[str, int] = ev.get("dimensions") or {}
        adversarial_defended = bool(ev.get("adversarial_edge_case_defended", False))

        pair = (cid, alvl)
        if pair not in pre_attempt_rows:
            base_row = con.execute(
                "SELECT * FROM student_mastery WHERE concept_id = ? AND academic_level = ?",
                (cid, alvl),
            ).fetchone()
            pre_attempt_rows[pair] = base_row
            attempt_counters[pair] = (
                (int(base_row["total_attempts"]) if base_row else 0) + 1,
                (int(base_row["independent_successes"]) if base_row else 0) + (1 if is_independent_win else 0),
                (int(base_row["assisted_successes"]) if base_row else 0) + (1 if is_assisted_win else 0),
                (int(base_row["unsuccessful_attempts"]) if base_row else 0)
                + (1 if outcome in ("incorrect", "abandoned") else 0),
            )

        cur = con.execute(
            "SELECT * FROM student_mastery WHERE concept_id = ? AND academic_level = ?",
            (cid, alvl),
        ).fetchone()
        base_row = pre_attempt_rows[pair]
        tot_att, ind_succ, ass_succ, fail_att = attempt_counters[pair]

        old_m = int(base_row["current_mastery"]) if base_row else 0
        running_m = int(cur["current_mastery"]) if cur else 0
        old_peak = int(cur["peak_mastery"]) if cur else 0
        target_m = int(cur["target_mastery"]) if cur else 4
        distinct_culprits = [c for c in resolved_culprits if c != cid]

        # Deterministic anti-inflation rules:
        # 1. Reading/following or walkthroughs can never exceed mastery 2.
        # 2. Assisted performance caps at 3.
        # 3. Level 4 requires >= 2 independent successes across distinct attempts.
        # 4. Level 5 requires >= 3 independent successes AND transfer/adversarial defense.
        guard_note = None
        if proposed_mastery is None:
            if is_independent_win:
                if ind_succ >= 3 and adversarial_defended:
                    cand_m = max(old_m, 5)
                elif ind_succ >= 2:
                    cand_m = max(old_m, 4)
                else:
                    cand_m = max(old_m, 3)
                    guard_note = "Held at 3/5: requires 2+ independent checks before promoting to 4/5."
            elif is_assisted_win:
                cap = 2 if assistance_level == "walkthrough" else 3
                cand_m = max(old_m, min(cap, 3)) if old_m < cap else old_m
            else:
                # Failed review drops an inflated level by 1 (unless culprit was a distinct prerequisite)
                cand_m = max(1, old_m - 1) if (old_m >= 3 and not distinct_culprits) else old_m
        else:
            pm = int(proposed_mastery)
            if outcome in ("incorrect", "abandoned"):
                cand_m = min(pm, old_m)
                if pm > old_m:
                    guard_note = "Blocked promotion on unsuccessful/incomplete attempt."
            elif assistance_level == "walkthrough" and pm > max(old_m, 2):
                cand_m = max(old_m, 2)
                guard_note = "Capped at 2/5: walkthrough/explanation-following cannot earn 3/5."
            elif not is_independent_win and pm > max(old_m, 3):
                cand_m = max(old_m, 3)
                guard_note = "Capped at 3/5: assisted attempts cannot earn >=4/5."
            elif pm >= 5 and (not is_independent_win or ind_succ < 3 or not adversarial_defended):
                cand_m = max(old_m, 4 if (is_independent_win and ind_succ >= 2) else 3)
                guard_note = "Capped below 5/5: Level 5 requires >=3 unassisted checks + adversarial/edge-case defense."
            elif pm >= 4 and (not is_independent_win or ind_succ < 2):
                cand_m = max(old_m, 3)
                guard_note = "Capped at 3/5: Level 4 requires >=2 unassisted checks (anti-inflation rule)."
            else:
                cand_m = max(0, min(5, pm))
        new_m = max(running_m, cand_m) if (is_independent_win or is_assisted_win) else cand_m

        new_peak = max(old_peak, new_m)
        # Confidence grows asymptotically toward 0.98 with independent checks
        new_conf = round(min(0.98, 1.0 - (0.65 ** max(1, ind_succ))) if ind_succ > 0 else 0.35, 3)

        dims: dict[str, int | None] = {}
        for d in DIMENSIONS:
            col = f"dim_{d}"
            prev_d = cur[col] if (cur and cur[col] is not None) else None
            if d in dim_updates and dim_updates[d] is not None:
                val_d = int(dim_updates[d])
                if val_d >= 4 and (not is_independent_win or ind_succ < 2):
                    val_d = min(val_d, 3)
                dims[col] = max(0, min(5, val_d))
            else:
                dims[col] = prev_d

        first_studied = (cur["first_studied_at"] if cur and cur["first_studied_at"] else ts)
        last_ind = ts if is_independent_win else (cur["last_independent_at"] if cur else None)

        con.execute(
            """
            INSERT INTO student_mastery (
                concept_id, academic_level, status, current_mastery, peak_mastery,
                target_mastery, confidence, dim_conceptual, dim_computational,
                dim_derivation, dim_proof, dim_application, dim_transfer,
                total_attempts, independent_successes, assisted_successes,
                unsuccessful_attempts, first_studied_at, last_studied_at, last_independent_at
            ) VALUES (?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(concept_id, academic_level) DO UPDATE SET
                status = CASE WHEN excluded.current_mastery >= student_mastery.target_mastery THEN 'assessed' ELSE 'active' END,
                current_mastery = excluded.current_mastery,
                peak_mastery = excluded.peak_mastery,
                confidence = excluded.confidence,
                dim_conceptual = excluded.dim_conceptual,
                dim_computational = excluded.dim_computational,
                dim_derivation = excluded.dim_derivation,
                dim_proof = excluded.dim_proof,
                dim_application = excluded.dim_application,
                dim_transfer = excluded.dim_transfer,
                total_attempts = excluded.total_attempts,
                independent_successes = excluded.independent_successes,
                assisted_successes = excluded.assisted_successes,
                unsuccessful_attempts = excluded.unsuccessful_attempts,
                last_studied_at = excluded.last_studied_at,
                last_independent_at = COALESCE(excluded.last_independent_at, student_mastery.last_independent_at)
            """,
            (
                cid,
                alvl,
                new_m,
                new_peak,
                target_m,
                new_conf,
                dims["dim_conceptual"],
                dims["dim_computational"],
                dims["dim_derivation"],
                dims["dim_proof"],
                dims["dim_application"],
                dims["dim_transfer"],
                tot_att,
                ind_succ,
                ass_succ,
                fail_att,
                first_studied,
                ts,
                last_ind,
            ),
        )

        fsrs_grade = grade_from_attempt(assistance_level, outcome, adversarial_defended)
        ev_id = _mint_id("ev")
        rationale = ev.get("rationale") or f"{mode} on {problem_id} ({outcome}, assistance={assistance_level})"
        if guard_note:
            rationale = f"{rationale} [{guard_note}]"

        con.execute(
            """
            INSERT INTO evidence_log (
                evidence_id, concept_id, academic_level, attempt_id, session_id,
                dimension, old_mastery, new_mastery, fsrs_grade, rationale, is_user_override, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (ev_id, cid, alvl, attempt_id, session_id, ktype, old_m, new_m, fsrs_grade, rationale, ts),
        )

        sched_info = update_schedule_with_fire(
            con,
            concept_id=cid,
            academic_level=alvl,
            knowledge_type=ktype,
            grade=fsrs_grade,
            culprit_concepts=resolved_culprits,
        )

        updates.append(
            {
                "concept_id": cid,
                "academic_level": alvl,
                "old_mastery": old_m,
                "new_mastery": new_m,
                "confidence": new_conf,
                "independent_successes": ind_succ,
                "guard_note": guard_note,
                "evidence_id": ev_id,
                "fsrs": sched_info,
            }
        )

    # Record observed misconceptions
    for mc in misconceptions_observed or []:
        mc_cid = resolve_concept_id(con, mc["concept_id"])
        desc = mc["description"].strip()
        existing = con.execute(
            "SELECT misconception_id, occurrences FROM misconceptions WHERE concept_id = ? AND description = ?",
            (mc_cid, desc),
        ).fetchone()
        if existing:
            con.execute(
                """
                UPDATE misconceptions
                SET occurrences = occurrences + 1, status = 'recurring', last_seen_at = ?
                WHERE misconception_id = ?
                """,
                (ts, existing["misconception_id"]),
            )
        else:
            con.execute(
                """
                INSERT INTO misconceptions
                (misconception_id, concept_id, description, status, occurrences, first_seen_at, last_seen_at)
                VALUES (?, ?, ?, 'active', 1, ?, ?)
                """,
                (_mint_id("mc"), mc_cid, desc, ts, ts),
            )

    # Resolve cleared misconceptions
    if misconceptions_resolved and updates:
        ev_ref = updates[0]["evidence_id"]
        for mc_id in misconceptions_resolved:
            con.execute(
                "UPDATE misconceptions SET status = 'resolved', resolved_evidence = ? WHERE misconception_id = ?",
                (ev_ref, mc_id),
            )

    # Render updated ASCII progress map for touched concepts
    touched_ids = [u["concept_id"] for u in updates]
    placeholders = ",".join("?" for _ in touched_ids)
    map_rows = (
        con.execute(
            f"""
            SELECT sm.*, c.title
            FROM student_mastery sm
            JOIN concepts c ON c.concept_id = sm.concept_id
            WHERE sm.concept_id IN ({placeholders})
            """,
            touched_ids,
        ).fetchall()
        if touched_ids
        else []
    )

    return {
        "attempt_id": attempt_id,
        "updates": updates,
        "ascii_skill_map": render_ascii_skill_map("Session Focus", [dict(r) for r in map_rows]),
    }


def override_mastery(
    con: sqlite3.Connection,
    concept_id: str,
    academic_level: str,
    new_mastery: int,
    reason: str,
) -> dict[str, Any]:
    cid = resolve_concept_id(con, concept_id)
    if academic_level not in ACADEMIC_LEVELS:
        raise ValueError(f"Invalid academic_level: {academic_level}")
    nm = max(0, min(5, int(new_mastery)))
    ts = now_iso()

    cur = con.execute(
        "SELECT current_mastery, peak_mastery FROM student_mastery WHERE concept_id = ? AND academic_level = ?",
        (cid, academic_level),
    ).fetchone()
    old_m = int(cur["current_mastery"]) if cur else 0
    peak_m = max(int(cur["peak_mastery"]) if cur else 0, nm)

    con.execute(
        """
        INSERT INTO student_mastery (
            concept_id, academic_level, status, current_mastery, peak_mastery,
            confidence, first_studied_at, last_studied_at
        ) VALUES (?, ?, 'assessed', ?, ?, 0.90, ?, ?)
        ON CONFLICT(concept_id, academic_level) DO UPDATE SET
            current_mastery = excluded.current_mastery,
            peak_mastery = excluded.peak_mastery,
            confidence = 0.90,
            last_studied_at = excluded.last_studied_at
        """,
        (cid, academic_level, nm, peak_m, ts, ts),
    )
    ev_id = _mint_id("ev_usr")
    con.execute(
        """
        INSERT INTO evidence_log (
            evidence_id, concept_id, academic_level, old_mastery, new_mastery,
            rationale, is_user_override, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (ev_id, cid, academic_level, old_m, nm, f"User override: {reason}", ts),
    )
    return {"concept_id": cid, "academic_level": academic_level, "old_mastery": old_m, "new_mastery": nm, "evidence_id": ev_id}


def get_grading_rubric(
    con: sqlite3.Connection,
    problem_id: str,
    reason: str,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Quarantined vault gate: blocks solution access while an Exam attempt is still open."""
    ts = now_iso()
    open_exam = con.execute(
        """
        SELECT attempt_id FROM problem_attempts
        WHERE problem_id = ? AND mode = 'exam' AND status = 'in_progress'
        LIMIT 1
        """,
        (problem_id,),
    ).fetchone()

    allowed = open_exam is None and reason in ("grade_completed", "post_3_failed_hints", "curriculum_audit")
    con.execute(
        """
        INSERT INTO vault_audit_log (audit_id, problem_id, session_id, reason, allowed, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (_mint_id("va"), problem_id, session_id, reason, 1 if allowed else 0, ts),
    )
    if not allowed:
        return {
            "allowed": False,
            "error": (
                "Vault access denied: an active Exam attempt is open on this problem, or reason is invalid. "
                "Complete/submit the exam attempt before inspecting the grading rubric."
            ),
        }

    vault_root = repo_root() / "assessments" / "vault"
    for md_file in sorted(vault_root.rglob("*.md")):
        text = md_file.read_text(encoding="utf-8")
        marker = f"### `{problem_id}`"
        if marker in text:
            idx = text.index(marker)
            rest = text[idx:]
            next_hdr = rest.find("\n### `", len(marker))
            section = rest[:next_hdr].strip() if next_hdr != -1 else rest.strip()
            return {"allowed": True, "problem_id": problem_id, "vault_file": str(md_file), "rubric_md": section}

    return {"allowed": True, "problem_id": problem_id, "rubric_md": None, "note": "No pre-authored vault entry found."}


def get_session_context(
    con: sqlite3.Connection,
    course_id: str | None = None,
    unit_id: str | None = None,
    mode: str = "learn",
    agent_client: str = "cli",
) -> dict[str, Any]:
    """Hydrate the bounded 5-layer tutoring context package (<8,000 tokens)."""
    ts = now_iso()
    root = repo_root()

    # Resume latest checkpointed/active session if course/unit omitted
    last_ses = con.execute(
        """
        SELECT * FROM sessions
        WHERE (? IS NULL OR course_id = ?)
        ORDER BY updated_at DESC LIMIT 1
        """,
        (course_id, course_id),
    ).fetchone()

    effective_course = course_id or (last_ses["course_id"] if last_ses else None)
    effective_unit = unit_id or (last_ses["unit_id"] if last_ses else None)

    session_id = _mint_id("ses")
    con.execute(
        """
        INSERT INTO sessions (session_id, agent_client, course_id, unit_id, mode, status, checkpoint_yaml, started_at, updated_at)
        VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?)
        """,
        (
            session_id,
            agent_client,
            effective_course,
            effective_unit,
            mode,
            last_ses["checkpoint_yaml"] if last_ses else "{}",
            ts,
            ts,
        ),
    )

    profile_path = root / "state" / "profile.yaml"
    profile_data = yaml.safe_load(profile_path.read_text(encoding="utf-8")) if profile_path.exists() else {}

    course_summary = None
    unit_spec = None
    unit_guide = None
    unit_concepts_state: list[dict[str, Any]] = []
    active_misconceptions: list[dict[str, Any]] = []

    if effective_course:
        from .graph import resolve_course_dir

        cdir = resolve_course_dir(root, effective_course)
        cpath = (cdir / "course.yaml") if cdir else (root / "curricula" / effective_course / "course.yaml")
        if cpath.exists():
            raw_c = yaml.safe_load(cpath.read_text(encoding="utf-8"))
            course_summary = {
                "course_id": raw_c.get("course_id"),
                "title": raw_c.get("title"),
                "academic_level": raw_c.get("academic_level"),
                "units": raw_c.get("units", []),
                "selected_resources": raw_c.get("selected_resources", {}),
            }

        units_dir = cpath.parent / "units"
        if units_dir.exists():
            for udir in sorted(units_dir.iterdir()):
                uyaml = udir / "unit.yaml"
                if not uyaml.exists():
                    continue
                udata = yaml.safe_load(uyaml.read_text(encoding="utf-8"))
                if effective_unit in (None, udir.name, udata.get("unit_id")):
                    effective_unit = udata.get("unit_id")
                    unit_spec = udata
                    gpath = udir / "guide.md"
                    if gpath.exists():
                        unit_guide = gpath.read_text(encoding="utf-8")[:6000]
                    break

    if unit_spec:
        for tc in unit_spec.get("target_concepts", []):
            try:
                cid = resolve_concept_id(con, tc["concept_id"])
            except ValueError:
                continue
            c_row = con.execute("SELECT title, summary_md, file_path FROM concepts WHERE concept_id = ?", (cid,)).fetchone()
            sm_row = con.execute(
                "SELECT * FROM student_mastery WHERE concept_id = ? AND academic_level = ?",
                (cid, unit_spec.get("academic_level", "honors")),
            ).fetchone()
            mcs = con.execute(
                "SELECT misconception_id, description, status, occurrences FROM misconceptions WHERE concept_id = ? AND status != 'resolved'",
                (cid,),
            ).fetchall()
            active_misconceptions.extend(dict(m) | {"concept_id": cid} for m in mcs)
            unit_concepts_state.append(
                {
                    "concept_id": cid,
                    "title": c_row["title"] if c_row else cid,
                    "target_mastery": tc.get("target_mastery", 4),
                    "current_mastery": int(sm_row["current_mastery"]) if sm_row else 0,
                    "confidence": float(sm_row["confidence"]) if sm_row else 0.0,
                    "independent_successes": int(sm_row["independent_successes"]) if sm_row else 0,
                    "canonical_file": c_row["file_path"] if c_row else None,
                    "summary": (c_row["summary_md"] if c_row else "")[:1500],
                }
            )

    last_cp = yaml.safe_load(last_ses["checkpoint_yaml"]) if (last_ses and last_ses["checkpoint_yaml"]) else None

    return {
        "session_id": session_id,
        "mode": mode,
        "layer_1_profile": profile_data,
        "layer_2_course": course_summary,
        "layer_3_unit": {
            "unit_spec": unit_spec,
            "guide_md": unit_guide,
            "concepts": unit_concepts_state,
            "active_misconceptions": active_misconceptions,
        },
        "layer_4_previous_checkpoint": last_cp,
    }


def checkpoint_session(
    con: sqlite3.Connection,
    session_id: str,
    checkpoint_data: dict[str, Any],
    status: str = "checkpointed",
    export_git_snapshot: bool = True,
) -> dict[str, Any]:
    ts = now_iso()
    payload = dict(checkpoint_data)
    payload["session_id"] = session_id
    payload["updated_at"] = ts
    cp_yaml = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
    cp_bytes = len(cp_yaml.encode("utf-8"))
    if cp_bytes > 1536:
        raise ValueError(f"Session checkpoint exceeds 1.5 KB bound ({cp_bytes} bytes > 1536 bytes); summarize more compactly.")

    con.execute(
        """
        UPDATE sessions
        SET status = ?, checkpoint_yaml = ?, updated_at = ?
        WHERE session_id = ?
        """,
        (status, cp_yaml, ts, session_id),
    )

    snap_path = None
    if export_git_snapshot:
        snap_path = str(export_mastery_snapshot(con))

    return {"session_id": session_id, "status": status, "bytes": len(cp_yaml.encode()), "snapshot_path": snap_path}


def export_mastery_snapshot(con: sqlite3.Connection, out_path: Path | None = None) -> Path:
    """Export a clean, deterministic, Git-diffable YAML snapshot of student mastery."""
    dest = out_path or (repo_root() / "state" / "mastery_snapshot.yaml")
    dest.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).astimezone()

    rows = con.execute(
        """
        SELECT sm.*, c.title, c.discipline, c.area
        FROM student_mastery sm
        JOIN concepts c ON c.concept_id = sm.concept_id
        ORDER BY sm.concept_id, sm.academic_level
        """
    ).fetchall()

    concepts_out: dict[str, Any] = {}
    for r in rows:
        cid = r["concept_id"]
        entry = concepts_out.setdefault(
            cid,
            {
                "title": r["title"],
                "discipline": r["discipline"],
                "area": r["area"],
                "levels": {},
            },
        )
        dims = {
            d: r[f"dim_{d}"]
            for d in DIMENSIONS
            if r[f"dim_{d}"] is not None
        }
        mcs = con.execute(
            """
            SELECT misconception_id, description, status, occurrences
            FROM misconceptions WHERE concept_id = ?
            ORDER BY first_seen_at
            """,
            (cid,),
        ).fetchall()
        scheds = con.execute(
            """
            SELECT knowledge_type, stability, difficulty, last_review_at, due_at
            FROM fsrs_schedules WHERE concept_id = ? AND academic_level = ?
            ORDER BY knowledge_type
            """,
            (cid, r["academic_level"]),
        ).fetchall()
        sched_dict = {}
        for s in scheds:
            el = max(0.0, (now - parse_iso(s["last_review_at"])).total_seconds() / 86400.0)
            sched_dict[s["knowledge_type"]] = {
                "stability_days": s["stability"],
                "difficulty": s["difficulty"],
                "estimated_retrievability": round(retrievability(el, s["stability"]), 3),
                "due_at": s["due_at"],
            }

        entry["levels"][r["academic_level"]] = {
            "status": r["status"],
            "current_mastery": r["current_mastery"],
            "peak_mastery": r["peak_mastery"],
            "target_mastery": r["target_mastery"],
            "confidence": r["confidence"],
            "dimensions": dims or None,
            "attempts": {
                "total": r["total_attempts"],
                "independent_successes": r["independent_successes"],
                "assisted_successes": r["assisted_successes"],
                "unsuccessful": r["unsuccessful_attempts"],
            },
            "notes": r["notes"] or None,
            "last_studied_at": r["last_studied_at"],
            "schedules": sched_dict or None,
            "misconceptions": [dict(m) for m in mcs] or None,
        }

    doc = {
        "schema_version": 1,
        "total_tracked_records": len(rows),
        "concepts": concepts_out,
    }
    dest.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return dest
