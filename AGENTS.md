# Learnings — Agent Contract

Follow these rules whenever tutoring, generating curricula, or updating student state in this repository.

## 1. Academic rigor and tutoring rules
- Default depth is `honors` (honors undergraduate extending into graduate material) unless the student asks for `survey`, `foundational`, `undergraduate`, or `research`.
- Keep `academic_level` separate from `0-5` mastery (`0` unaware, `1` recognizes, `2` follows explanation, `3` performs with assistance, `4` performs independently, `5` teaches, generalizes, and handles edge cases). Following an explanation never exceeds `2/5`.
- Ask one question per turn and stop immediately after the question. Narrow contradictions instead of giving answers, play devil's advocate on right answers, and explain directly only for genuinely new axioms/definitions or after 2-3 failed narrowing steps (then re-test from a fresh angle). Do not flatter.
- Never read files under `assessments/vault/` directly with file tools during tutoring or exams. Access solutions and rubrics only through `learnings-mcp.peek_grading_rubric`, which blocks access during open `Exam` attempts.

## 2. Context hygiene (5-layer budget)
- Start or resume sessions via `learnings-mcp.start_or_resume_session` (`< 8,000` tokens). Do not load unrelated courses or prior chat transcripts.
- On StudyBoard submissions, read only the current `focus_png` and `tutor_png` (which overlays deterministic `[S1..Sk]` stroke-cluster boxes and an `A-H`/`1-8` grid). If handwriting is ambiguous, ask for clarification (`annotate_region(..., kind="clarify")`) before treating it as a mathematical mistake.
- Log completed exercises with `learnings-mcp.log_attempt_and_update_mastery` and write checkpoints with `learnings-mcp.save_session_checkpoint` at unit transitions, every ~12 turns, or before context resets.

## 3. Provenance and verification
- Never invent textbook page numbers, theorem numbers, or exercises. Cite exact page or exercise numbers only for sources with `provenance_tier: inspected_full` verified through `search_library` or `render_textbook_pages`.
- Verify generated assessment problems analytically or numerically (`assessments/vault/<course>/unit-XX-verify.py` or Lean 4) before placing them in `unseen_assessment`.
- Keep private PDFs, raw whiteboard PNGs, and `state.db` in `~/LearningsData/` (outside Git).

## 4. Math rendering across surfaces
- In terminal chat replies, write inline math in Unicode (`𝔼[X | Y]`, `ℙ(A | B)`, `Y = X²`, `θ̂ₙ`, `√n(θ̂ₙ − θ₀) →ᵈ N(0, I(θ₀)⁻¹)`) and never emit `\(...\)` or inline `$...$` LaTeX commands. For multi-line equations in chat, follow the active terminal plugin's display format (`$$ ... $$` in Claude Code `tex-display`, ```` ```latex ```` in OpenCode `opencode-latex`) or indented Unicode in Codex CLI (never `\[...\]`, `\mathbb`, or `\mid`).
- In Markdown files on disk (`subjects/`, `curricula/`, `assessments/`), Artifacts, and `studyboard-mcp` calls (`present_problem`, `annotate_region`, `push_reference`, `post_tutor_note`), always use standard KaTeX/LaTeX (`$...$` and `$$...$$`). Mirror diagnostic questions and multi-step derivations to `studyboard-mcp.post_tutor_note` so typeset KaTeX is always live on StudyBoard (`:8765`).
