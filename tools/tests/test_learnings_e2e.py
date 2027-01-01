"""End-to-end unit and integration tests for Learnings (Graph, Anti-Inflation Mastery, FSRS-6+FIRe, Vault Quarantine, StudyBoard v2)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from learnings_tools.db import connect
from learnings_tools.fsrs_fire import (
    build_daily_queue,
    fsrs_step,
    initial_state,
    retrievability,
    update_schedule_with_fire,
)
from learnings_tools.graph import (
    GraphValidationError,
    compute_outer_fringe,
    sync_graph_to_db,
)
from learnings_tools.mastery import (
    checkpoint_session,
    get_grading_rubric,
    get_session_context,
    override_mastery,
    record_attempt,
)
from learnings_tools.rasterize import cluster_strokes, render_page_views


def _seed_workspace_dir() -> Path:
    from learnings_tools.config import toolkit_root

    tk = toolkit_root()
    if (tk / "workspace" / "subjects").is_dir():
        return (tk / "workspace").resolve()
    return tk.resolve()


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    import shutil

    repo_copy = tmp_path / "workspace_repo"
    shutil.copytree(_seed_workspace_dir(), repo_copy)
    monkeypatch.setenv("LEARNINGS_REPO", str(repo_copy))
    data_dir = tmp_path / "LearningsData"
    data_dir.mkdir()
    monkeypatch.setenv("LEARNINGS_DATA", str(data_dir))
    db_file = data_dir / "state.db"
    with connect(db_file) as con:
        sync_graph_to_db(con)
    return db_file


def test_graph_sync_and_cycle_detection(tmp_path: Path, isolated_db: Path) -> None:
    with connect(isolated_db) as con:
        n_concepts = con.execute("SELECT COUNT(*) AS n FROM concepts").fetchone()["n"]
        assert n_concepts >= 20
        fringe = compute_outer_fringe(con)
        # Root concept with no prerequisites must be in the initial KST outer fringe
        fringe_ids = {f["concept_id"] for f in fringe}
        assert "mathematics.foundations.proof_techniques" in fringe_ids

    # Build a synthetic cyclic repo and confirm sync_graph_to_db rejects the cycle
    bad_repo = tmp_path / "bad_repo"
    (bad_repo / "subjects" / "math" / "core").mkdir(parents=True)
    for slug, dep in [("a", "math.core.b"), ("b", "math.core.a")]:
        (bad_repo / "subjects" / "math" / "core" / f"{slug}.md").write_text(
            f"""---
concept_id: math.core.{slug}
title: Node {slug}
discipline: math
area: core
levels_available: [honors]
default_target_level: honors
edges:
  requires:
    - target: {dep}
---
Body.
""",
            encoding="utf-8",
        )
    with connect(tmp_path / "bad.db") as con:
        with pytest.raises(GraphValidationError, match="Cycle detected"):
            sync_graph_to_db(con, root=bad_repo)


def test_anti_inflation_mastery_and_override(isolated_db: Path) -> None:
    with connect(isolated_db) as con:
        # 0. Failed attempt can never promote mastery even if LLM proposes 3
        r0 = record_attempt(
            con,
            problem_id="stat.mle.p01",
            concept_evaluations=[
                {"concept_id": "statistics.mle", "academic_level": "honors", "proposed_mastery": 3}
            ],
            assistance_level="none",
            outcome="incorrect",
        )
        assert r0["updates"][0]["new_mastery"] == 0

        # 1. Walkthrough / reading can never exceed 2/5 even if LLM asks for 4/5
        r1 = record_attempt(
            con,
            problem_id="stat.mle.p01",
            concept_evaluations=[
                {"concept_id": "statistics.mle", "academic_level": "honors", "proposed_mastery": 4}
            ],
            assistance_level="walkthrough",
            outcome="correct",
        )
        assert r1["updates"][0]["new_mastery"] == 2

        # 2. First unassisted win caps at 3/5 EVEN if multiple evaluations for the same (concept, level) appear in 1 attempt
        r2 = record_attempt(
            con,
            problem_id="stat.mle.p02",
            concept_evaluations=[
                {"concept_id": "statistics.mle", "academic_level": "honors", "knowledge_type": "derivation", "proposed_mastery": 4},
                {"concept_id": "statistics.mle", "academic_level": "honors", "knowledge_type": "proof", "proposed_mastery": 4},
            ],
            assistance_level="none",
            outcome="correct",
        )
        assert r2["updates"][0]["new_mastery"] == 3
        assert r2["updates"][1]["new_mastery"] == 3
        assert r2["updates"][1]["independent_successes"] == 1
        assert "requires >=2 unassisted checks" in (r2["updates"][0]["guard_note"] or "")

        # 2b. outcome="pending" cannot be used to finalize an attempt
        with pytest.raises(ValueError, match="pending"):
            record_attempt(
                con,
                problem_id="stat.mle.p02b",
                concept_evaluations=[{"concept_id": "statistics.mle", "academic_level": "honors"}],
                assistance_level="none",
                outcome="pending",
            )

        # 3. Second unassisted win promotes cleanly to 4/5!
        r3 = record_attempt(
            con,
            problem_id="stat.mle.p03",
            concept_evaluations=[
                {"concept_id": "statistics.mle", "academic_level": "honors", "proposed_mastery": 4}
            ],
            assistance_level="none",
            outcome="correct",
        )
        assert r3["updates"][0]["new_mastery"] == 4
        assert r3["updates"][0]["independent_successes"] == 2

        # 4. Manual user override logs is_user_override=1
        ov = override_mastery(con, "statistics.mle", "honors", 3, "Want more practice on sandwich proof")
        assert ov["new_mastery"] == 3
        ev_row = con.execute("SELECT is_user_override FROM evidence_log WHERE evidence_id = ?", (ov["evidence_id"],)).fetchone()
        assert ev_row["is_user_override"] == 1


def test_fsrs6_forgetting_curve_and_fire_propagation(isolated_db: Path) -> None:
    # At elapsed == stability, FSRS-6 retrievability must equal 0.90
    s0, d0 = initial_state(3)
    assert abs(retrievability(s0, s0) - 0.90) < 1e-4
    s_recall, _, _ = fsrs_step(s0, d0, s0, 3)
    s_lapse, _, _ = fsrs_step(s0, d0, s0, 1)
    assert s_recall > s0
    assert s_lapse < s0

    t0 = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(days=3)

    with connect(isolated_db) as con:
        # Review prerequisite `mathematics.statistics.likelihood_identifiability` at t0
        base = update_schedule_with_fire(
            con,
            concept_id="mathematics.statistics.likelihood_identifiability",
            academic_level="honors",
            knowledge_type="derivation",
            grade=3,
            reviewed_at=t0,
        )
        old_s = base["stability_days"]

        # 3 days later, succeed unassisted on `mathematics.statistics.mle`, which encompasses likelihood_identifiability (w=0.85)
        adv = update_schedule_with_fire(
            con,
            concept_id="mathematics.statistics.mle",
            academic_level="honors",
            knowledge_type="proof",
            grade=3,
            reviewed_at=t1,
        )
        prop_ids = {p["concept_id"] for p in adv["fire_propagated"]}
        assert "mathematics.statistics.likelihood_identifiability" in prop_ids

        updated_anc = con.execute(
            "SELECT stability, implicit_credit_acc FROM fsrs_schedules WHERE concept_id = 'mathematics.statistics.likelihood_identifiability'"
        ).fetchone()
        assert updated_anc["stability"] > old_s
        assert updated_anc["implicit_credit_acc"] >= 0.8

        # Build queue 20 days later and check Spaced Repetition Compression
        plan = build_daily_queue(con, available_minutes=45, now_dt=t0 + timedelta(days=20), sync_nextup=False)
        assert plan["total_due_before_compression"] >= 2
        assert len(plan["review_queue"]) >= 1


def test_exam_vault_quarantine_and_checkpoint_roundtrip(isolated_db: Path) -> None:
    with connect(isolated_db) as con:
        ctx = get_session_context(con, course_id="stat-ml-honors", unit_id="stat-ml-honors.u04", mode="exam")
        sid = ctx["session_id"]

        # Open an in-progress exam attempt on stat.mle.e01
        con.execute(
            """
            INSERT INTO problem_attempts (
                attempt_id, session_id, problem_id, mode, status, assistance_level, outcome, started_at
            ) VALUES ('att_exam_open', ?, 'stat.mle.e01', 'exam', 'in_progress', 'none', 'pending', '2027-01-01T00:00:00Z')
            """,
            (sid,),
        )
        denied = get_grading_rubric(con, "stat.mle.e01", reason="grade_completed", session_id=sid)
        assert denied["allowed"] is False

        # Complete exam attempt -> vault rubric unlocks!
        record_attempt(
            con,
            session_id=sid,
            problem_id="stat.mle.e01",
            concept_evaluations=[{"concept_id": "mathematics.statistics.mle", "academic_level": "honors"}],
            assistance_level="none",
            outcome="correct",
            mode="exam",
            score_fraction=0.95,
        )
        allowed = get_grading_rubric(con, "stat.mle.e01", reason="grade_completed", session_id=sid)
        assert allowed["allowed"] is True
        assert "Gamma" in (allowed["rubric_md"] or "")

        # Save compact session checkpoint and hydrate in a fresh session
        cp = checkpoint_session(
            con,
            session_id=sid,
            checkpoint_data={"covered": ["Unit 04 Exam"], "next": "Unit 05 EM"},
            export_git_snapshot=False,
        )
        assert cp["bytes"] < 1500
        resumed = get_session_context(con, course_id="stat-ml-honors")
        assert resumed["layer_4_previous_checkpoint"]["next"] == "Unit 05 EM"


def test_studyboard_stroke_clustering_and_rasterizer(tmp_path: Path) -> None:
    strokes = [
        # Cluster S1 (top equation line)
        {"c": "#161616", "w": 2.4, "pts": [[100, 120, 0.5], [140, 122, 0.6], [180, 120, 0.5]]},
        {"c": "#161616", "w": 2.4, "pts": [[195, 118, 0.5], [230, 121, 0.6]]},
        # Cluster S2 (second equation line, 140px lower)
        {"c": "#2457d6", "w": 2.4, "pts": [[105, 270, 0.5], [175, 272, 0.7]]},
    ]
    clusters = cluster_strokes(strokes)
    assert len(clusters) == 2
    assert clusters[0]["cluster_id"] == "S1"
    assert clusters[1]["cluster_id"] == "S2"

    views = render_page_views(strokes, tmp_path / "out", prefix="page-001")
    assert views["empty"] is False
    for key in ("full_png", "focus_png", "tutor_png"):
        p = Path(views[key])
        assert p.exists() and p.stat().st_size > 1000


def test_studyboard_http_daemon_and_mcp_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer
    from learnings_tools import studyboard_daemon, studyboard_mcp

    data_dir = tmp_path / "LearningsData"
    data_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("LEARNINGS_DATA", str(data_dir))
    monkeypatch.setenv("LEARNINGS_REPO", str(_seed_workspace_dir()))
    fake_home = tmp_path / "home"
    fake_home.mkdir(exist_ok=True)
    monkeypatch.setattr(Path, "home", staticmethod(lambda: fake_home))

    # Pick free ephemeral port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("STUDYBOARD_PORT", str(port))

    tok = studyboard_daemon.get_or_create_token()
    studyboard_daemon.StudyBoardHandler.token = tok
    srv = ThreadingHTTPServer(("127.0.0.1", port), studyboard_daemon.StudyBoardHandler)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        pres = json.loads(
            studyboard_mcp.present_problem(
                problem_id="stat.mle.p02",
                prompt_markdown_latex="Compute $I_1(\\lambda)$ for $\\operatorname{Poisson}(\\lambda)$.",
                mode_badge="Problem Set",
            )
        )
        assert pres["presented"] is True
        base_seq = pres["baseline_submit_seq"]

        # Simulate iPad tapping "Hint ?" with two equation clusters
        strokes_payload = {
            "intent": "hint",
            "cur": 0,
            "pages": [
                [
                    {"c": "#161616", "w": 2.4, "pts": [[80, 110, 0.6], [150, 112, 0.6]]},
                    {"c": "#161616", "w": 2.4, "pts": [[85, 240, 0.6], [160, 242, 0.6]]},
                ]
            ],
        }
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/submit",
            data=json.dumps(strokes_payload).encode("utf-8"),
            method="POST",
            headers={"x-board-key": tok, "content-type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200

        waited = json.loads(studyboard_mcp.wait_for_submission(since_seq=base_seq, timeout_seconds=5))
        assert waited["submitted"] is True
        last = waited["submit"]["last"]
        assert last["intent"] == "hint"
        assert len(last["clusters"]) == 2
        assert Path(last["tutor_png"]).exists()

        ann = json.loads(
            studyboard_mcp.annotate_region(
                target_cluster_or_label="S2",
                banner_markdown_latex="Check sign of $\\ell_1''(\\lambda)$ in S2.",
                kind="warning",
            )
        )
        assert ann["annotated"] is True
        assert ann["annotations"][0]["cluster_id"] == "S2"
        assert len(ann["annotations"][0]["bbox"]) == 4

        # Live KaTeX Tutor Feed roundtrip: present_problem + annotate_region + post_tutor_note all populate tutor_feed
        note_res = json.loads(
            studyboard_mcp.post_tutor_note(
                markdown_latex="What is $\\mathbb{E}[X \\mid Y]$ as a function of $Y$, and why?",
                title="Question 1",
                kind="question",
            )
        )
        assert note_res["posted"] is True
        assert note_res["feed_count"] == 3
        assert note_res["feed_seq"] == 3

        # Identical consecutive post_tutor_note is deduplicated
        dup_res = json.loads(
            studyboard_mcp.post_tutor_note(
                markdown_latex="What is $\\mathbb{E}[X \\mid Y]$ as a function of $Y$, and why?",
                title="Question 1",
                kind="question",
            )
        )
        assert dup_res["feed_count"] == 3
        assert dup_res["feed_seq"] == 3

        st_after = json.loads(studyboard_mcp.board_status())
        assert st_after["tutor_feed_count"] == 3

        req_state = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/state",
            headers={"x-board-key": tok},
        )
        with urllib.request.urlopen(req_state, timeout=5) as resp_st:
            raw_state = json.loads(resp_st.read().decode("utf-8"))
        feed_entries = raw_state["prompt"]["tutor_feed"]
        assert [e["kind"] for e in feed_entries] == ["problem", "feedback", "question"]
        assert feed_entries[-1]["title"] == "Question 1"
        assert "\\mathbb{E}[X \\mid Y]" in feed_entries[-1]["markdown_latex"]

        # Malformed payloads on PUT /api/prompt, POST /api/submit, and POST /api/resume must return 400 without mutating state
        import urllib.error

        def _fetch_board_state() -> dict[str, object]:
            with urllib.request.urlopen(req_state, timeout=5) as r_st:
                st_payload = json.loads(r_st.read().decode("utf-8"))
            return {k: st_payload[k] for k in ("doc", "prompt", "submit")}

        state_before_bad = _fetch_board_state()

        bad_msg_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/prompt",
            data=json.dumps({"add_tutor_message": {"title": "Empty", "content_md": "   "}}).encode("utf-8"),
            method="PUT",
            headers={"x-board-key": tok, "content-type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_bad_msg:
            urllib.request.urlopen(bad_msg_req, timeout=5)
        assert exc_bad_msg.value.code == 400
        assert _fetch_board_state() == state_before_bad

        list_body_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/prompt",
            data=b'["not", "an", "object"]',
            method="PUT",
            headers={"x-board-key": tok, "content-type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_list_body:
            urllib.request.urlopen(list_body_req, timeout=5)
        assert exc_list_body.value.code == 400
        assert _fetch_board_state() == state_before_bad

        for post_ep in ("/api/submit", "/api/resume"):
            bad_post_req = urllib.request.Request(
                f"http://127.0.0.1:{port}{post_ep}",
                data=b'["invalid"]',
                method="POST",
                headers={"x-board-key": tok, "content-type": "application/json"},
            )
            with pytest.raises(urllib.error.HTTPError) as exc_bad_post:
                urllib.request.urlopen(bad_post_req, timeout=5)
            assert exc_bad_post.value.code == 400
            assert _fetch_board_state() == state_before_bad

        # Stale pre-2.2 daemon that omits tutor_feed must raise RuntimeError rather than claiming posted=True
        orig_api = studyboard_mcp._api
        monkeypatch.setattr(studyboard_mcp, "_api", lambda *_a, **_kw: {"ok": True, "prompt": {}})
        with pytest.raises(RuntimeError, match="predates Tutor Feed"):
            studyboard_mcp.post_tutor_note("Test $x$", title="Q", kind="question")
        monkeypatch.setattr(studyboard_mcp, "_api", orig_api)

        # Security regression checks: /static//etc/passwd must return 404, and non-ASCII token must return 403

        with pytest.raises(urllib.error.HTTPError) as exc_static:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/static//etc/passwd", timeout=5)
        assert exc_static.value.code == 404

        with pytest.raises(urllib.error.HTTPError) as exc_auth:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state?t=%C3%A9", timeout=5)
        assert exc_auth.value.code == 403

        # Stale strokes save for an older problem_id/attempt_id must be rejected with 409 Conflict
        stale_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/strokes",
            data=json.dumps({"cur": 0, "pages": [[]], "problem_id": "old.prob", "attempt_id": "att_old"}).encode("utf-8"),
            method="PUT",
            headers={"x-board-key": tok, "content-type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_stale:
            urllib.request.urlopen(stale_req, timeout=5)
        assert exc_stale.value.code == 409
    finally:
        srv.shutdown()
        srv.server_close()


def test_mcp_stdio_protocol_handshake() -> None:
    import anyio
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from learnings_tools.config import toolkit_root

    async def _check() -> None:
        for bin_name, expected_tools in [
            ("learnings-mcp", {"start_or_resume_session"}),
            ("studyboard-mcp", {"present_problem", "post_tutor_note"}),
        ]:
            exe = toolkit_root() / "bin" / bin_name
            params = StdioServerParameters(command=str(exe), args=[])
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools_res = await session.list_tools()
                    tool_names = {t.name for t in tools_res.tools}
                    assert expected_tools <= tool_names

    anyio.run(_check)



def test_paper_learning_path_and_discovery(tmp_path: Path, isolated_db: Path) -> None:
    from learnings_tools.graph import academic_discovery, create_paper_learning_path

    # Copy schemas + subjects into a temp repo root so paper path writes into tmp_path
    fake_repo = tmp_path / "repo"
    (fake_repo / "curricula" / "papers").mkdir(parents=True)

    with connect(isolated_db) as con:
        res = create_paper_learning_path(
            con,
            paper_slug="masked-diffusion-lm",
            title="Simplified and Generalized Masked Diffusion for Discrete Data",
            required_concepts=[
                "machine_learning.probabilistic_models.latent_variables_em_vi",
                "mathematics.statistics.mle",
            ],
            authors="Sahoo et al.",
            root=fake_repo,
        )
        gaps = res["ordered_gap_concepts"]
        # Foundational proof_techniques must come before downstream mle and latent_variables_em_vi!
        assert gaps.index("mathematics.foundations.proof_techniques") < gaps.index("mathematics.statistics.mle")
        assert gaps.index("mathematics.statistics.mle") < gaps.index(
            "machine_learning.probabilistic_models.latent_variables_em_vi"
        )
        assert (fake_repo / "curricula" / "papers" / "masked-diffusion-lm" / "course.yaml").is_file()

        disc = academic_discovery(con, days=30)
        assert "ready_to_learn_outer_fringe" in disc
        assert len(disc["area_coverage_and_neglected"]) >= 10


def test_studyboard_explorer_qr_grid_and_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer
    from learnings_tools import studyboard_daemon, studyboard_mcp

    data_dir = tmp_path / "LearningsData"
    data_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("LEARNINGS_DATA", str(data_dir))
    monkeypatch.setenv("LEARNINGS_REPO", str(_seed_workspace_dir()))
    fake_home = tmp_path / "home"
    fake_home.mkdir(exist_ok=True)
    monkeypatch.setattr(Path, "home", staticmethod(lambda: fake_home))

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("STUDYBOARD_PORT", str(port))

    tok = studyboard_daemon.get_or_create_token()
    studyboard_daemon.StudyBoardHandler.token = tok
    srv = ThreadingHTTPServer(("127.0.0.1", port), studyboard_daemon.StudyBoardHandler)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        # 1. Verify /api/qr.svg serves an offline SVG QR code
        req_qr = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/qr.svg", headers={"x-board-key": tok}
        )
        with urllib.request.urlopen(req_qr, timeout=5) as resp:
            svg_bytes = resp.read()
            assert resp.status == 200
            assert b"<svg" in svg_bytes

        # 2. Verify /explorer and /api/explorer JSON graph payload
        req_exp = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/explorer", headers={"x-board-key": tok}
        )
        with urllib.request.urlopen(req_exp, timeout=10) as resp:
            exp_data = json.loads(resp.read().decode("utf-8"))
            assert len(exp_data["nodes"]) >= 20
            assert len(exp_data["benchmarks"]) >= 3

        # 3. Present problem, submit strokes, push reference, annotate by grid cell "B2:D4", then clear and resume strokes!
        studyboard_mcp.present_problem("stat.mle.p03", "Derive $\\hat{\\theta}_{\\mathrm{MLE}}$.")
        studyboard_mcp.push_reference("Rayleigh Density", "$p_\\theta(x) = \\frac{2x}{\\theta}e^{-x^2/\\theta}$")

        strokes_payload = {
            "intent": "submit",
            "note": "Check step 2",
            "cur": 0,
            "pages": [[{"c": "#161616", "w": 2.4, "pts": [[50, 60, 0.5], [220, 180, 0.6]]}]],
        }
        req_sub = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/submit",
            data=json.dumps(strokes_payload).encode("utf-8"),
            method="POST",
            headers={"x-board-key": tok, "content-type": "application/json"},
        )
        with urllib.request.urlopen(req_sub, timeout=5) as resp:
            assert resp.status == 200

        grid_ann = json.loads(
            studyboard_mcp.annotate_region(
                target_cluster_or_label="B2:D4",
                banner_markdown_latex="Inspect integral limits in B2:D4.",
                kind="clarify",
            )
        )
        assert grid_ann["annotations"][0]["cluster_id"] == "B2:D4"
        assert len(grid_ann["annotations"][0]["bbox"]) == 4

        atts = json.loads(studyboard_mcp.list_or_compare_attempts("stat.mle.p03"))
        assert len(atts["attempts"]) == 1
        folder = atts["attempts"][0]["folder"]

        # Clear board for a new attempt, then reload previous strokes via resume_problem
        studyboard_mcp.present_problem("stat.mle.p03", "Retry problem.", clear_board=True)
        resumed = json.loads(studyboard_mcp.resume_problem(folder))
        assert resumed["ok"] is True
        assert resumed["views"]["empty"] is False
    finally:
        srv.shutdown()
        srv.server_close()


def test_installer_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import yaml
    from learnings_tools.ingest import _sync_catalog_yaml
    from learnings_tools.installer import install_into_agents

    fake_home = tmp_path / "home"
    (fake_home / ".claude").mkdir(parents=True)
    (fake_home / "bin").mkdir(parents=True)
    # Dangling symlink in ~/bin/studyboard-server must be skipped without FileExistsError
    (fake_home / "bin" / "studyboard-server").symlink_to(tmp_path / "deleted_checkout" / "studyboard-server")
    (fake_home / ".claude.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(Path, "home", staticmethod(lambda: fake_home))

    res = install_into_agents(dry_run=False)
    assert any("learnings-mcp" in a for a in res["actions"])
    assert any("skip existing CLI" in a for a in res["actions"])
    assert (fake_home / "bin" / "learnings").is_symlink()
    cfg = json.loads((fake_home / ".claude.json").read_text(encoding="utf-8"))
    assert "learnings-mcp" in cfg["mcpServers"]
    assert "studyboard-mcp" in cfg["mcpServers"]
    assert (fake_home / ".claude" / "skills" / "learn" / "SKILL.md").is_file()

    # Verify _sync_catalog_yaml preserves seeded catalog entries not yet present in doc_sources
    fake_repo = tmp_path / "cat_repo"
    (fake_repo / "resources").mkdir(parents=True)
    (fake_repo / "resources" / "catalog.yaml").write_text(
        yaml.safe_dump({"sources": [{"source_id": "casella-berger-2e", "title": "Statistical Inference"}]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("LEARNINGS_REPO", str(fake_repo))
    with connect(tmp_path / "cat.db") as con:
        con.execute(
            """
            INSERT INTO doc_sources (
                source_id, title, authors, year, format, provenance_tier,
                has_text_layer, total_pdf_pages, sha256, page_offset, academic_level, notes, ingested_at
            ) VALUES ('wasserman-2004', 'All of Statistics', 'Wasserman', 2004, 'pdf', 'inspected_full',
                      1, 450, 'abc', 17, 'honors', '', '2027-01-01T00:00:00Z')
            """
        )
        _sync_catalog_yaml(con)
    synced = yaml.safe_load((fake_repo / "resources" / "catalog.yaml").read_text(encoding="utf-8"))
    sids = {entry["source_id"] for entry in synced["sources"]}
    assert {"casella-berger-2e", "wasserman-2004"} <= sids

    # Verify source_id validation blocks path traversal and short 2-page PDFs detect text layer
    import pymupdf as fitz
    from learnings_tools.ingest import cache_transcribed_chunk, ingest_pdf, validate_source_id

    for bad_id in ("../escape", "/abs/path", "nested/id"):
        with pytest.raises(ValueError, match="Invalid source_id"):
            validate_source_id(bad_id)

    short_pdf = tmp_path / "short.pdf"
    doc = fitz.open()
    pg = doc.new_page()
    pg.insert_text((72, 72), "Theorem 1.1 Let X_1, ..., X_n be i.i.d. random variables with finite variance.")
    doc.save(str(short_pdf))
    doc.close()

    monkeypatch.setenv("LEARNINGS_DATA", str(tmp_path / "short_data"))
    with connect(tmp_path / "short_data" / "state.db") as con:
        ing = ingest_pdf(con, source_id="short-notes", pdf_path=short_pdf, title="Short Notes")
        assert ing["has_text_layer"] is True
        assert ing["chunks_indexed"] >= 1
        vlm = cache_transcribed_chunk(
            con, source_id="short-notes", printed_page=1, chunk_type="remark", content_md="Verified VLM remark"
        )
        # Re-ingesting identical PDF preserves verified VLM transcription
        ingest_pdf(con, source_id="short-notes", pdf_path=short_pdf, title="Short Notes")
        kept = con.execute("SELECT chunk_id, section FROM doc_chunks WHERE chunk_id = ?", (vlm["chunk_id"],)).fetchone()
        assert kept is not None

        # Replacing with a different PDF retains VLM transcription marked invalidated and reports count
        short_pdf_v2 = tmp_path / "short_v2.pdf"
        doc2 = fitz.open()
        pg2 = doc2.new_page()
        pg2.insert_text((72, 72), "Theorem 1.2 Second edition statement with updated hypotheses and proof.")
        doc2.save(str(short_pdf_v2))
        doc2.close()

        ing_v2 = ingest_pdf(con, source_id="short-notes", pdf_path=short_pdf_v2, title="Short Notes 2e")
        assert ing_v2["invalidated_transcriptions_retained"] == 1
        inv_row = con.execute("SELECT section, content_md FROM doc_chunks WHERE chunk_id = ?", (vlm["chunk_id"],)).fetchone()
        assert inv_row is not None and inv_row["section"].startswith("[INVALIDATED:")
        assert inv_row["content_md"].endswith("\nVerified VLM remark")

        # If _sync_catalog_yaml fails during replacement, stored source.pdf and DB sha256 roll back together
        from learnings_tools import ingest as ingest_mod

        stored_before = (tmp_path / "short_data" / "library" / "short-notes" / "source.pdf").read_bytes()
        sha_before = con.execute("SELECT sha256 FROM doc_sources WHERE source_id = 'short-notes'").fetchone()["sha256"]
        monkeypatch.setattr(ingest_mod, "_sync_catalog_yaml", lambda _c: (_ for _ in ()).throw(OSError("disk full")))
        with pytest.raises(OSError, match="disk full"):
            ingest_pdf(con, source_id="short-notes", pdf_path=short_pdf, title="Rollback Test")
        assert (tmp_path / "short_data" / "library" / "short-notes" / "source.pdf").read_bytes() == stored_before
        assert con.execute("SELECT sha256 FROM doc_sources WHERE source_id = 'short-notes'").fetchone()["sha256"] == sha_before
