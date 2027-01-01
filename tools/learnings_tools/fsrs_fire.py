"""FSRS-6 + FIRe (Fractional Implicit Repetition) hierarchical spaced repetition engine."""
from __future__ import annotations

import json
import math
import sqlite3
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import MODALITY_EST_MINUTES
from .db import now_iso

# Official FSRS-6 default 21-parameter weights (open-spaced-repetition)
FSRS6_WEIGHTS: tuple[float, ...] = (
    0.2120,  # w0:  S0(Again)
    1.2931,  # w1:  S0(Hard)
    2.3065,  # w2:  S0(Good)
    8.2956,  # w3:  S0(Easy)
    6.4133,  # w4:  D0 baseline
    0.8334,  # w5:  D0 slope / delta slope
    3.0194,  # w6:  D damping
    0.0010,  # w7:  D mean-reversion weight
    1.8722,  # w8:  recall growth base
    0.1666,  # w9:  S damping exponent
    0.7960,  # w10: R gain factor
    1.4835,  # w11: fail base
    0.0614,  # w12: fail D exponent
    0.2629,  # w13: fail S exponent
    1.6483,  # w14: fail R factor
    0.6014,  # w15: Hard penalty
    1.8729,  # w16: Easy bonus
    0.5425,  # w17: short-term factor
    0.0912,  # w18: short-term offset
    0.0658,  # w19: short-term decay
    0.1542,  # w20: forgetting curve decay exponent
)

DESIRED_RETENTION = 0.90
FIRE_MIN_WEIGHT = 0.15
FIRE_MAX_HOPS = 3


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def retrievability(elapsed_days: float, stability: float, w: tuple[float, ...] = FSRS6_WEIGHTS) -> float:
    """FSRS-6 power-law forgetting curve R(t, S) where R(S, S) == 0.90."""
    if elapsed_days <= 0.0:
        return 1.0
    s = max(stability, 0.05)
    decay = -w[20]
    factor = (0.9 ** (1.0 / decay)) - 1.0
    return float((1.0 + factor * (elapsed_days / s)) ** decay)


def next_interval_days(
    stability: float,
    desired_retention: float = DESIRED_RETENTION,
    w: tuple[float, ...] = FSRS6_WEIGHTS,
) -> float:
    s = max(stability, 0.1)
    decay = -w[20]
    factor = (0.9 ** (1.0 / decay)) - 1.0
    interval = (s / factor) * ((desired_retention ** (1.0 / decay)) - 1.0)
    return max(0.25, round(interval, 2))


def initial_state(grade: int, w: tuple[float, ...] = FSRS6_WEIGHTS) -> tuple[float, float]:
    """Return (S0, D0) for first review with grade in {1,2,3,4}."""
    g = int(_clamp(grade, 1, 4))
    s0 = max(0.1, w[g - 1])
    d0 = _clamp(w[4] - math.exp(w[5] * (g - 1)) + 1.0, 1.0, 10.0)
    return round(s0, 4), round(d0, 4)


def fsrs_step(
    stability: float,
    difficulty: float,
    elapsed_days: float,
    grade: int,
    w: tuple[float, ...] = FSRS6_WEIGHTS,
) -> tuple[float, float, float]:
    """Return (new_stability, new_difficulty, current_retrievability)."""
    g = int(_clamp(grade, 1, 4))
    s = max(stability, 0.1)
    d = _clamp(difficulty, 1.0, 10.0)
    r = retrievability(elapsed_days, s, w)

    # Difficulty update with linear damping and mean reversion to D0(Easy)
    _, d0_easy = initial_state(4, w)
    delta_d = -w[6] * (g - 3.0)
    d_prime = d + delta_d * ((10.0 - d) / 9.0)
    new_d = _clamp(w[7] * d0_easy + (1.0 - w[7]) * d_prime, 1.0, 10.0)

    if elapsed_days < 1.0:
        # FSRS-6 short-term (same-day) stability update using w[17..19]
        s_short = s * math.exp(w[17] * (g - 3.0 + w[18])) * (s ** (-w[19]))
        if g >= 3:
            s_short = max(s, s_short)
        new_s = _clamp(s_short, 0.1, 3650.0)
    elif g == 1:
        # Lapse / forgotten
        s_fail = (
            w[11]
            * (d ** (-w[12]))
            * (((s + 1.0) ** w[13]) - 1.0)
            * math.exp(w[14] * (1.0 - r))
        )
        new_s = _clamp(min(s, s_fail), 0.1, 3650.0)
    else:
        hard_penalty = w[15] if g == 2 else 1.0
        easy_bonus = w[16] if g == 4 else 1.0
        inc = (
            math.exp(w[8])
            * (11.0 - d)
            * (s ** (-w[9]))
            * (math.exp(w[10] * (1.0 - r)) - 1.0)
            * hard_penalty
            * easy_bonus
        )
        new_s = _clamp(s * (1.0 + inc), 0.1, 3650.0)

    return round(new_s, 4), round(new_d, 4), round(r, 4)


def grade_from_attempt(assistance_level: str, outcome: str, fast_and_adversarial: bool = False) -> int:
    """Deterministic mapping from attempt assistance & outcome to FSRS grade 1..4."""
    if outcome in ("incorrect", "abandoned", "pending"):
        return 1
    if outcome == "partial" or assistance_level in ("major_hint", "walkthrough"):
        return 1
    if assistance_level == "minor_hint":
        return 2
    # Unassisted ("none" or pure handwriting "clarification")
    return 4 if fast_and_adversarial else 3


def encompassed_ancestors(con: sqlite3.Connection, root_concept_id: str) -> dict[str, float]:
    """Compute maximal fractional implicit repetition weights down `encompasses` edges."""
    best: dict[str, float] = {}
    frontier: list[tuple[str, float, int]] = [(root_concept_id, 1.0, 0)]
    while frontier:
        node, prod_w, depth = frontier.pop(0)
        if depth >= FIRE_MAX_HOPS:
            continue
        rows = con.execute(
            "SELECT target_id, weight FROM concept_edges WHERE source_id = ? AND rel_type = 'encompasses'",
            (node,),
        ).fetchall()
        for row in rows:
            tgt = row["target_id"]
            if tgt == root_concept_id:
                continue
            nw = prod_w * float(row["weight"] or 0.5)
            if nw < FIRE_MIN_WEIGHT:
                continue
            if nw > best.get(tgt, 0.0):
                best[tgt] = round(nw, 4)
                frontier.append((tgt, nw, depth + 1))
    return best


def update_schedule_with_fire(
    con: sqlite3.Connection,
    concept_id: str,
    academic_level: str,
    knowledge_type: str,
    grade: int,
    culprit_concepts: list[str] | None = None,
    reviewed_at: datetime | None = None,
) -> dict[str, Any]:
    """Apply explicit FSRS-6 update to concept_id and propagate FIRe credit/penalties."""
    now_dt = reviewed_at or datetime.now(timezone.utc).astimezone()
    ts = now_dt.isoformat(timespec="seconds")
    sched_id = f"{concept_id}::{academic_level}::{knowledge_type}"

    cur = con.execute(
        "SELECT * FROM fsrs_schedules WHERE schedule_id = ?", (sched_id,)
    ).fetchone()

    raw_culprits = list(culprit_concepts or [])
    self_is_culprit = concept_id in raw_culprits
    culprits = [c for c in raw_culprits if c != concept_id]

    # If failure was strictly caused by a distinct prerequisite culprit (and the tested concept itself
    # is NOT an identified culprit), hold advanced node steady (1-day recheck) and penalize culprits.
    if grade == 1 and culprits and not self_is_culprit:
        penalized = [_apply_culprit_lapse(con, culp, now_dt) for culp in culprits]
        recheck_due = (now_dt + timedelta(days=1.0)).isoformat(timespec="seconds")
        if cur is not None:
            con.execute(
                "UPDATE fsrs_schedules SET due_at = ?, last_review_at = ? WHERE schedule_id = ?",
                (recheck_due, ts, sched_id),
            )
            return {
                "schedule_id": sched_id,
                "held_for_prerequisite_remediation": True,
                "due_at": recheck_due,
                "culprits_penalized": penalized,
                "fire_propagated": [],
            }
        s_init, d_init = initial_state(2)
        con.execute(
            """
            INSERT INTO fsrs_schedules (
                schedule_id, concept_id, academic_level, knowledge_type,
                stability, difficulty, last_review_at, due_at,
                implicit_credit_acc, reps, lapses
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0.0, 1, 0)
            """,
            (sched_id, concept_id, academic_level, knowledge_type, s_init, d_init, ts, recheck_due),
        )
        return {
            "schedule_id": sched_id,
            "held_for_prerequisite_remediation": True,
            "due_at": recheck_due,
            "culprits_penalized": penalized,
            "fire_propagated": [],
        }

    # If both the tested concept and distinct prerequisites were culprits, penalize those prerequisites too
    # while applying the ordinary grade-1 lapse update to `concept_id` below.
    also_penalized = [_apply_culprit_lapse(con, culp, now_dt) for culp in culprits] if (grade == 1 and culprits) else []

    if cur is None:
        s_new, d_new = initial_state(grade)
        reps = 1
        lapses = 1 if grade == 1 else 0
    else:
        elapsed = max(0.0, (now_dt - parse_iso(cur["last_review_at"])).total_seconds() / 86400.0)
        s_new, d_new, _ = fsrs_step(cur["stability"], cur["difficulty"], elapsed, grade)
        reps = int(cur["reps"]) + 1
        lapses = int(cur["lapses"]) + (1 if grade == 1 else 0)

    ivl = next_interval_days(s_new)
    due_at = (now_dt + timedelta(days=ivl)).isoformat(timespec="seconds")

    con.execute(
        """
        INSERT INTO fsrs_schedules (
            schedule_id, concept_id, academic_level, knowledge_type,
            stability, difficulty, last_review_at, due_at,
            implicit_credit_acc, reps, lapses
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?)
        ON CONFLICT(schedule_id) DO UPDATE SET
            stability = excluded.stability,
            difficulty = excluded.difficulty,
            last_review_at = excluded.last_review_at,
            due_at = excluded.due_at,
            implicit_credit_acc = 0.0,
            reps = excluded.reps,
            lapses = excluded.lapses
        """,
        (sched_id, concept_id, academic_level, knowledge_type, s_new, d_new, ts, due_at, reps, lapses),
    )

    # Downward FIRe implicit credit propagation on unassisted success (grade >= 3)
    propagated: list[dict[str, Any]] = []
    if grade >= 3:
        anc_weights = encompassed_ancestors(con, concept_id)
        for anc_id, weight in anc_weights.items():
            anc_rows = con.execute(
                "SELECT * FROM fsrs_schedules WHERE concept_id = ?", (anc_id,)
            ).fetchall()
            alpha = min(1.0, 0.75 * weight)
            for arow in anc_rows:
                elapsed_a = max(
                    0.0, (now_dt - parse_iso(arow["last_review_at"])).total_seconds() / 86400.0
                )
                # Avoid inflating stability when review happened immediately after ancestor was studied
                if elapsed_a < 0.25:
                    continue
                s_target, _, _ = fsrs_step(arow["stability"], arow["difficulty"], elapsed_a, 3)
                s_interp = round((1.0 - alpha) * arow["stability"] + alpha * s_target, 4)
                if s_interp > arow["stability"]:
                    new_ivl = next_interval_days(s_interp)
                    # Anchor new due date from last_review_at + updated interval (or now + fractional step)
                    base_due = parse_iso(arow["last_review_at"]) + timedelta(days=new_ivl)
                    min_push = now_dt + timedelta(days=max(0.5, alpha * new_ivl * 0.5))
                    final_due = max(base_due, min_push).isoformat(timespec="seconds")
                    con.execute(
                        """
                        UPDATE fsrs_schedules
                        SET stability = ?, due_at = ?, implicit_credit_acc = implicit_credit_acc + ?
                        WHERE schedule_id = ?
                        """,
                        (s_interp, final_due, weight, arow["schedule_id"]),
                    )
                    propagated.append(
                        {
                            "concept_id": anc_id,
                            "schedule_id": arow["schedule_id"],
                            "weight": weight,
                            "old_stability": arow["stability"],
                            "new_stability": s_interp,
                            "new_due_at": final_due,
                        }
                    )

    return {
        "schedule_id": sched_id,
        "stability_days": s_new,
        "difficulty": d_new,
        "interval_days": ivl,
        "due_at": due_at,
        "fire_propagated": propagated,
    }


def _apply_culprit_lapse(con: sqlite3.Connection, culprit_id: str, now_dt: datetime) -> dict[str, Any]:
    rows = con.execute("SELECT * FROM fsrs_schedules WHERE concept_id = ?", (culprit_id,)).fetchall()
    ts = now_dt.isoformat(timespec="seconds")
    if not rows:
        c = con.execute("SELECT default_level FROM concepts WHERE concept_id = ?", (culprit_id,)).fetchone()
        lvl = c["default_level"] if c else "honors"
        s0, d0 = initial_state(1)
        sid = f"{culprit_id}::{lvl}::conceptual"
        due = (now_dt + timedelta(hours=6)).isoformat(timespec="seconds")
        con.execute(
            """
            INSERT OR REPLACE INTO fsrs_schedules
            (schedule_id, concept_id, academic_level, knowledge_type, stability, difficulty,
             last_review_at, due_at, implicit_credit_acc, reps, lapses)
            VALUES (?, ?, ?, 'conceptual', ?, ?, ?, ?, 0.0, 1, 1)
            """,
            (sid, culprit_id, lvl, s0, d0, ts, due),
        )
        return {"concept_id": culprit_id, "schedule_id": sid, "new_stability": s0, "due_at": due}

    row = rows[0]
    elapsed = max(0.0, (now_dt - parse_iso(row["last_review_at"])).total_seconds() / 86400.0)
    s_new, d_new, _ = fsrs_step(row["stability"], row["difficulty"], elapsed, 1)
    due = (now_dt + timedelta(hours=6)).isoformat(timespec="seconds")
    con.execute(
        """
        UPDATE fsrs_schedules
        SET stability = ?, difficulty = ?, last_review_at = ?, due_at = ?, lapses = lapses + 1
        WHERE schedule_id = ?
        """,
        (s_new, d_new, ts, due, row["schedule_id"]),
    )
    return {
        "concept_id": culprit_id,
        "schedule_id": row["schedule_id"],
        "new_stability": s_new,
        "due_at": due,
    }


@dataclass
class QueueItem:
    schedule_id: str
    concept_id: str
    title: str
    academic_level: str
    knowledge_type: str
    est_minutes: int
    retrievability: float
    due_at: str
    priority_score: float
    knockouts: list[str]
    has_active_misconception: bool


def build_daily_queue(
    con: sqlite3.Connection,
    available_minutes: int = 45,
    now_dt: datetime | None = None,
    sync_nextup: bool = False,
) -> dict[str, Any]:
    """Build a Spaced Repetition Compressed (SRC) review & progression queue."""
    now = now_dt or datetime.now(timezone.utc).astimezone()
    horizon = now + timedelta(hours=18)

    rows = con.execute(
        """
        SELECT f.*, c.title
        FROM fsrs_schedules f
        JOIN concepts c ON c.concept_id = f.concept_id
        """
    ).fetchall()

    due_candidates: list[dict[str, Any]] = []
    due_concept_set: set[str] = set()
    for r in rows:
        due_dt = parse_iso(r["due_at"])
        elapsed = max(0.0, (now - parse_iso(r["last_review_at"])).total_seconds() / 86400.0)
        ret = retrievability(elapsed, r["stability"])
        if due_dt <= horizon or ret <= DESIRED_RETENTION:
            due_concept_set.add(r["concept_id"])
            mc = con.execute(
                "SELECT COUNT(*) AS n FROM misconceptions WHERE concept_id = ? AND status != 'resolved'",
                (r["concept_id"],),
            ).fetchone()["n"]
            out_deg = con.execute(
                "SELECT COUNT(*) AS n FROM concept_edges WHERE target_id = ? AND rel_type = 'requires'",
                (r["concept_id"],),
            ).fetchone()["n"]
            est = MODALITY_EST_MINUTES.get(r["knowledge_type"], 8)
            due_candidates.append(
                {
                    "row": r,
                    "ret": ret,
                    "est": est,
                    "has_mc": mc > 0,
                    "downstream_count": int(out_deg),
                    "ancestors": encompassed_ancestors(con, r["concept_id"]),
                }
            )

    # Greedy Spaced Repetition Compression: pick items whose encompasses cone knocks out other due items
    selected: list[QueueItem] = []
    covered_concepts: set[str] = set()
    minutes_used = 0
    review_budget = max(10, int(available_minutes * 0.65)) if due_candidates else 0

    remaining = list(due_candidates)
    while remaining and minutes_used < review_budget:
        best_idx = -1
        best_score = -1.0
        best_knockouts: list[str] = []

        for idx, cand in enumerate(remaining):
            r = cand["row"]
            cid = r["concept_id"]
            if cid in covered_concepts and r["knowledge_type"] in ("definition", "conceptual"):
                continue
            if minutes_used + cand["est"] > available_minutes:
                continue

            knockouts = [
                anc for anc, w in cand["ancestors"].items()
                if anc in due_concept_set and anc not in covered_concepts and w >= 0.4
            ]
            urgency = max(0.02, 1.0 - cand["ret"])
            importance = 1.0 + 0.25 * min(cand["downstream_count"], 6) + (0.6 if cand["has_mc"] else 0.0)
            compression_bonus = 1.0 + 0.55 * len(knockouts)
            score = (urgency * importance * compression_bonus) / max(1.0, cand["est"] ** 0.6)
            if score > best_score:
                best_score = score
                best_idx = idx
                best_knockouts = knockouts

        if best_idx < 0:
            break

        chosen = remaining.pop(best_idx)
        r = chosen["row"]
        selected.append(
            QueueItem(
                schedule_id=r["schedule_id"],
                concept_id=r["concept_id"],
                title=r["title"],
                academic_level=r["academic_level"],
                knowledge_type=r["knowledge_type"],
                est_minutes=chosen["est"],
                retrievability=round(chosen["ret"], 3),
                due_at=r["due_at"],
                priority_score=round(best_score, 4),
                knockouts=best_knockouts,
                has_active_misconception=chosen["has_mc"],
            )
        )
        minutes_used += chosen["est"]
        covered_concepts.add(r["concept_id"])
        covered_concepts.update(best_knockouts)

    # Fill remaining minutes with active/outer-fringe learning recommendation
    study_minutes_left = max(0, available_minutes - minutes_used)
    active_focus = con.execute(
        """
        SELECT sm.concept_id, c.title, sm.academic_level, sm.current_mastery, sm.target_mastery
        FROM student_mastery sm
        JOIN concepts c ON c.concept_id = sm.concept_id
        WHERE sm.status = 'active' AND sm.current_mastery < sm.target_mastery
        ORDER BY sm.last_studied_at DESC NULLS LAST
        LIMIT 2
        """
    ).fetchall()

    nextup_result = None
    if sync_nextup and (selected or active_focus):
        summary_parts = [f"{len(selected)} review(s)"] if selected else []
        if active_focus:
            summary_parts.append(active_focus[0]["title"])
        title = f"Learnings: {' + '.join(summary_parts)}"
        total_est = min(available_minutes, minutes_used + (study_minutes_left if active_focus else 0))
        nextup_result = _push_single_nextup_block(title, max(15, total_est))

    return {
        "generated_at": now_iso(),
        "available_minutes": available_minutes,
        "review_minutes": minutes_used,
        "new_learning_minutes": study_minutes_left,
        "total_due_before_compression": len(due_candidates),
        "compressed_knockouts": sorted(covered_concepts - {i.concept_id for i in selected}),
        "review_queue": [i.__dict__ for i in selected],
        "active_learning_focus": [dict(r) for r in active_focus],
        "nextup_sync": nextup_result,
    }


def _push_single_nextup_block(title: str, est_minutes: int) -> dict[str, Any]:
    """Add or update a single local Learnings block in `nextup` without spamming per-concept tasks."""
    try:
        listed = subprocess.run(
            ["nextup", "list", "--all", "--json"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        if listed.returncode == 0 and listed.stdout.strip():
            data = json.loads(listed.stdout)
            items = data if isinstance(data, list) else data.get("items", [])
            for it in items:
                if str(it.get("title", "")).startswith("Learnings:") and not it.get("done"):
                    tid = it.get("id")
                    if tid:
                        updated = subprocess.run(
                            ["nextup", "set", str(tid), "--est", f"{est_minutes}m", "--when", "today"],
                            capture_output=True,
                            text=True,
                            timeout=8,
                            check=False,
                        )
                        if updated.returncode != 0:
                            return {
                                "action": "error",
                                "id": tid,
                                "returncode": updated.returncode,
                                "reason": (updated.stderr or updated.stdout).strip(),
                            }
                        return {"action": "updated_existing", "id": tid, "est_minutes": est_minutes}
        added = subprocess.run(
            ["nextup", "add", title, "--est", str(est_minutes), "--when", "today"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        return {
            "action": "added",
            "returncode": added.returncode,
            "output": added.stdout.strip() or added.stderr.strip(),
        }
    except FileNotFoundError:
        return {"action": "skipped", "reason": "nextup CLI not on PATH"}
    except Exception as exc:
        return {"action": "error", "reason": str(exc)}
