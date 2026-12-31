# Architecture

`Learnings-Kit` separates deterministic academic state management (implemented in Python and SQLite behind MCP tools) from pedagogical judgment and handwritten step evaluation (handled by the language model through three reusable skills).

## System topology

```mermaid
flowchart TB
    subgraph Interfaces["Student interfaces"]
        CLI["Coding Agent CLI (Claude Code / Codex / Antigravity / OpenCode)"]
        IPAD["iPad + Apple Pencil (StudyBoard v2 PWA with offline KaTeX)"]
        WEB["Local Browser (/explorer knowledge graph & benchmarks)"]
    end

    subgraph Skills["Agent skills (skills/)"]
        SK_L["learn (daily session router & 9-mode inner loop)"]
        SK_C["curriculum-architect (6-step course & paper builder)"]
        SK_S["socratic-tutor (maieutic questioning & 0-5 rubric)"]
    end

    subgraph Engine["Deterministic Python runtime (tools/learnings_tools/)"]
        MCP_L["learnings-mcp (graph, mastery guards, FSRS-6 + FIRe, Math-IR, vault gate)"]
        MCP_B["studyboard-mcp + HTTP daemon (:8765, stroke clustering, QR pairing)"]
        SYM["Verification scripts (SymPy / NumPy / optional Lean 4)"]
    end

    subgraph GitRoot["Git repository (portable Markdown + YAML)"]
        SUB["subjects/ (canonical concepts & typed DAG edges)"]
        CUR["curricula/ (courses, 3-file units, paper paths)"]
        VLT["assessments/vault/ (quarantined rubrics & verification scripts)"]
        BMK["benchmarks/ (university honors degree matrices)"]
        SNP["state/mastery_snapshot.yaml"]
    end

    subgraph PrivateRoot["~/LearningsData (local-only, mode 0700)"]
        DB[("state.db (SQLite WAL + FTS5)")]
        LIB["library/ (private PDFs, offsets, rendered scanned pages)"]
        BRD["board/ (vector strokes, full.png, focus.png, tutor.png)"]
    end

    CLI --> Skills
    Skills --> MCP_L
    Skills --> MCP_B
    SK_C --> SYM
    IPAD <--> MCP_B
    WEB <--> MCP_B
    MCP_B --> BRD
    MCP_L <--> SUB
    MCP_L <--> CUR
    MCP_L --> VLT
    MCP_L <--> BMK
    MCP_L --> SNP
    MCP_L <--> DB
    MCP_L <--> LIB
```

## Core invariants

### 1. Canonical concepts without course duplication
Definitions, theorem statements, misconceptions, and dependency edges live once under `subjects/<discipline>/<area>/<slug>.md` with a permanent dotted identifier (for example, `mathematics.linear_algebra.eigendecomposition`). Multiple courses (linear algebra, multivariate statistics, quantum mechanics, machine learning) reference that single node from their `unit.yaml` files. `learnings sync` validates every node against `schemas/concept.schema.json` and rejects cycles in `requires`, `encompasses`, and `part_of` edges.

### 2. Anti-inflation student mastery model
Academic depth (`survey`, `foundational`, `undergraduate`, `honors`, `graduate`, `research`) is stored separately from demonstrated mastery (`0` to `5`) across six dimensions (`conceptual`, `computational`, `derivation`, `proof`, `application`, `transfer`). `mastery.py` enforces promotion guards in code:

- Following a walkthrough or explanation caps at `2/5`, regardless of what score the model proposes.
- Assisted solutions (`minor_hint`, `major_hint`) cap at `3/5`.
- Level `4/5` (independent performance) requires at least two distinct unassisted (`assistance_level="none"`) successes recorded in `problem_attempts`.
- Level `5/5` requires at least three unassisted successes plus explicit edge-case or adversarial defense.
- Every mastery change writes an immutable row to `evidence_log` linking the attempt, rationale, and FSRS grade. Manual fixes go through `learnings override`, flagged with `is_user_override = 1`.

### 3. Hierarchical spaced repetition (FSRS-6 + FIRe)
Scheduling complex derivations and proofs as independent flashcards creates a review backlog of basic prerequisites. `fsrs_fire.py` combines the 21-parameter **FSRS-6** forgetting curve ($R(t, S)$ calibrated so $R(S, S) = 0.90$) with **Fractional Implicit Repetition (FIRe)** over weighted `encompasses` edges:

- When you pass an unassisted review (`Good` or `Easy`) on an advanced node $u$, fractional credit $w = \prod e.\text{weight}$ propagates down `encompasses` paths up to 3 hops ($w \ge 0.15$), advancing prerequisite stabilities via convex interpolation toward a full review step.
- When you fail a composite problem because of a specific prerequisite gap (`culprit_concepts`), the culprit prerequisite receives the lapse and immediate remediation without wiping out the advanced concept's stability.
- When building a time-boxed session (`get_daily_review_plan`), greedy Spaced Repetition Compression picks due problems whose `encompasses` cone clears other due prerequisites at the same time.

### 4. Five-layer context hygiene and solution quarantine
To prevent context rot over multi-year use and multi-hour sessions:

- `start_or_resume_session` hydrates at most five bounded layers (`< 8,000` tokens total): student profile, course outline, active unit concepts and misconceptions, the previous session's `< 1.5 KB` YAML checkpoint, and the active problem.
- Worked solutions and grading rubrics live in `assessments/vault/` and are excluded from session context. The tutor can only retrieve a rubric via `peek_grading_rubric`, which logs access in `vault_audit_log` and blocks calls while an `Exam` attempt on that problem is still `in_progress`.

### 5. Spatial grounding on StudyBoard v2
Off-the-shelf vision-language models often misplace raw pixel bounding boxes on blank whiteboards. StudyBoard v2 solves this deterministically in `rasterize.py`:

1. The iPad canvas stores time-ordered vector strokes in world coordinates.
2. On submission (`Clarify ?`, `Hint ?`, or `Submit`), the server computes stroke bounding boxes and runs connected-components clustering (weighting horizontal equation proximity tighter than vertical line spacing) to group strokes into reading-order expression clusters `S1`, `S2`, ..., `Sk`.
3. The server writes `full.png` (clean full page), `focus.png` (cropped around the last 25 strokes), and `tutor.png` (overlaid with a faint `A-H` by `1-8` coordinate grid and blue `[S1..Sk]` boxes).
4. The tutor inspects `focus.png` and `tutor.png`, then calls `annotate_region(target_cluster_or_label="S3", ...)`. The daemon resolves `"S3"` (or a grid range like `"B2:D4"`) back into exact world coordinates and renders a non-destructive SVG callout box on the iPad.

### 6. Calibrated textbook provenance
Every source in `doc_sources` carries a `provenance_tier` (`inspected_full`, `inspected_toc`, or `catalog_only`), SHA-256 digest, and calibrated `page_offset` (`pdf_page = printed_page + page_offset`). Digital PDFs are segmented at `Theorem`, `Definition`, `Lemma`, `Proof`, `Example`, `Remark`, and `Exercise` headers (handling both `Theorem 7.3` and Springer `7.3 Theorem` numbering) into SQLite FTS5 with normalized LaTeX operator tokens. Scanned PDFs (`has_text_layer = 0`) use `render_textbook_pages` to slice calibrated 170-DPI page PNGs on demand and `save_transcribed_chunk` to cache verified Markdown + LaTeX into FTS5.
