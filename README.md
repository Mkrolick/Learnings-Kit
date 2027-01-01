# Learnings-Kit

A local-first education home base and iPad mathematical whiteboard for coding agents (Claude Code, Codex CLI, Antigravity/Gemini CLI, and OpenCode). It pairs a canonical cross-discipline knowledge graph, an honors curriculum generator, a strict 0-to-5 Socratic tutor, a hierarchical spaced-repetition engine (FSRS-6 + FIRe), and StudyBoard v2 (an Apple Pencil whiteboard with offline KaTeX and spatial stroke-cluster error highlighting).

![StudyBoard v2 iPad canvas with KaTeX problem banner and S4 stroke-cluster highlight](docs/images/studyboard-ipad.png)

![Local Knowledge Explorer showing topological DAG, KST Outer Fringe, and KaTeX concept inspector](docs/images/explorer-graph.png)

## System overview

```mermaid
flowchart TB
    subgraph Interfaces["Student interfaces"]
        CLI["Coding Agent CLI (Claude Code / Codex / Antigravity / OpenCode)"]
        IPAD["iPad + Apple Pencil (StudyBoard v2 PWA with offline KaTeX)"]
        WEB["Local Browser (/explorer DAG, queue & degree benchmarks)"]
    end

    subgraph Skills["Portable skills (skills/)"]
        SK_L["learn (daily session router & 9 tutoring modes)"]
        SK_C["curriculum-architect (6-step course & paper-path builder)"]
        SK_S["socratic-tutor (maieutic loop & 0-5 mastery rubric)"]
    end

    subgraph Runtime["Deterministic Python runtime (tools/learnings_tools/)"]
        MCP_L["learnings-mcp (graph validator, mastery guards, FSRS-6 + FIRe, Math-IR)"]
        MCP_B["studyboard-mcp + HTTP daemon (:8765, S1..Sk clustering, QR pairing)"]
        SYM["Symbolic verification (SymPy / NumPy / optional Lean 4)"]
    end

    subgraph GitRepo["Versioned curriculum repo (Markdown + YAML)"]
        SUB["subjects/ (canonical concepts & typed edges)"]
        CUR["curricula/ (courses, 3-file units, paper paths)"]
        VLT["assessments/vault/ (quarantined rubrics & verification scripts)"]
        BMK["benchmarks/ (university honors degree matrices)"]
        SNP["state/mastery_snapshot.yaml"]
    end

    subgraph LocalData["~/LearningsData (private local store, mode 0700)"]
        DB[("state.db (SQLite WAL + FTS5)")]
        LIB["library/ (private PDFs, page offsets, 170-DPI scanned pages)"]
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
    MCP_L -->|"Gated rubric lookup"| VLT
    MCP_L <--> BMK
    MCP_L --> SNP
    MCP_L <--> DB
    MCP_L <--> LIB
```

## What is in here

| Piece | What it does | Where it lives |
|---|---|---|
| Knowledge graph | Canonical concept nodes shared across disciplines (`subjects/<discipline>/<area>/<slug>.md`) with typed edges (`requires`, `recommended`, `encompasses`, `applied_in`, `special_case_of`), JSON Schema validation, DAG cycle checks, and Knowledge Space Theory outer-fringe queries | `subjects/`, `schemas/`, `tools/learnings_tools/graph.py` |
| Student state and FSRS-6 + FIRe | Local SQLite database (`~/LearningsData/state.db`, WAL + FTS5) tracking 0-to-5 mastery across 6 cognitive dimensions (`conceptual`, `computational`, `derivation`, `proof`, `application`, `transfer`), misconceptions, append-only evidence logs, and FSRS-6 forgetting curves coupled with Fractional Implicit Repetition (FIRe) credit propagation down prerequisite graphs | `tools/learnings_tools/mastery.py`, `tools/learnings_tools/fsrs_fire.py` |
| StudyBoard v2 and Knowledge Explorer | Local Python server (`:8765`) serving an infinite-canvas iPad Apple Pencil whiteboard (`board.html`) with bundled offline KaTeX, `Clarify ?` / `Hint ?` / `Submit` controls, reference drawer, attempt history and stroke resume, deterministic `[S1..Sk]` stroke-cluster spatial annotations, offline QR pairing, and a browser graph explorer (`/explorer`) | `tools/learnings_tools/studyboard_daemon.py`, `tools/learnings_tools/rasterize.py`, `tools/learnings_tools/static/` |
| Math-IR textbook ingestion | Calibrates printed-page offsets (`pdf_page = printed_page + offset`), splits digital PDFs along theorem/definition/proof/exercise boundaries into FTS5 + LaTeX-token indexes, and renders 170-DPI page crops on demand for scanned textbooks | `tools/learnings_tools/ingest.py` |
| Quarantined solution vault | Keeps grading rubrics and symbolic verification scripts (`SymPy` / `NumPy`) out of normal tutoring context and blocks access automatically while an `Exam` attempt is open | `assessments/vault/`, `learnings-mcp` |
| Agent skills and MCP servers | Two stdio MCP servers (`learnings-mcp`, `studyboard-mcp`) and three portable skills (`learn`, `curriculum-architect`, `socratic-tutor`) installed across your coding agents | `skills/`, `bin/`, `tools/learnings_tools/installer.py` |

## Cross-discipline knowledge graph and KST outer fringe

Concepts are defined once under `subjects/` and referenced across mathematics, physics, computer science, and machine learning. `query_graph` colors each node from live SQLite mastery and computes the Knowledge Space Theory **Outer Fringe** (every unmastered concept whose hard `requires` prerequisites are satisfied):

```mermaid
flowchart LR
    classDef mastered fill:#dcfce7,stroke:#15803d,color:#111,stroke-width:2px
    classDef active fill:#dbeafe,stroke:#1d4ed8,color:#111,stroke-width:2px
    classDef due fill:#ffedd5,stroke:#c2410c,color:#111,stroke-width:2px
    classDef fringe fill:#f3e8ff,stroke:#6d28d9,color:#111,stroke-width:2px
    classDef unexp fill:#f3f4f6,stroke:#9ca3af,color:#555

    PRF["Proof Techniques (Honors 4/5)"]:::mastered
    MVC["Multivariable Taylor & Hessians (Honors 4/5)"]:::mastered
    EIG["Spectral Theorem & PSD Matrices (Honors 4/5, Due)"]:::due
    RV["Random Variables & Moments (Honors 4/5)"]:::mastered

    CONV["Modes of Convergence & Slutsky (Honors 4/5)"]:::mastered
    KL["KL Divergence & Info Inequalities (Honors 4/5)"]:::mastered
    LIK["Identifiability, Likelihood & Sufficiency (Honors 4/5)"]:::mastered
    CONC["Sub-Gaussian Concentration (Outer Fringe)"]:::fringe

    MLE["Maximum Likelihood Estimation (Honors 3/5, Active)"]:::active
    FI["Fisher Information & Cramer-Rao (Outer Fringe)"]:::fringe

    QM["Quantum Operators & Commutators (Outer Fringe)"]:::fringe
    SM["Statistical Mechanics & Free Energy (Outer Fringe)"]:::fringe
    EM["Latent Variables, EM, VI & Diffusion (Unexplored)"]:::unexp
    LRT["Neyman-Pearson & Wilks LRT (Unexplored)"]:::unexp
    SLT["ERM & Rademacher Complexity (Unexplored)"]:::unexp

    PRF ==> MVC
    PRF ==> EIG
    MVC ==> RV
    RV ==> CONV
    RV ==> KL
    RV ==> LIK
    RV ==> CONC

    LIK ==> MLE
    KL ==> MLE
    CONV ==> MLE
    MVC ==> MLE

    LIK ==> FI
    EIG ==> FI
    MVC ==> FI

    EIG ==> QM
    KL ==> SM
    MLE ==> EM
    KL ==> EM
    MLE ==> LRT
    FI ==> LRT
    CONC ==> SLT
    MLE ==> SLT
```

## StudyBoard v2 spatial grounding loop

Vision-language models often misplace raw pixel coordinates on blank whiteboards. When you tap `Clarify ?`, `Hint ?`, or `Submit`, `rasterize.py` groups your time-ordered vector strokes into reading-order expression clusters (`S1`, `S2`, ..., `Sk`) and renders a grid-annotated `tutor.png` for the model while keeping your iPad screen clean:

![Tutor spatial grounding view overlaying an A-H by 1-8 coordinate grid and blue S1..S4 expression cluster boxes](docs/images/studyboard-tutor-overlay.png)

```mermaid
sequenceDiagram
    participant Tutor as Coding Agent (learn + socratic-tutor)
    participant Board as studyboard-mcp + Local Daemon (:8765)
    participant iPad as iPad Safari/PWA (Apple Pencil)
    participant LMCP as learnings-mcp + SQLite (state.db)

    Tutor->>LMCP: start_or_resume_session & select_problem
    LMCP-->>Tutor: Bounded 5-layer context (<8k tokens, solutions quarantined)
    Tutor->>Board: present_problem (offline KaTeX prompt card)
    Board->>iPad: Render problem card & reset canvas
    Note over iPad: Student writes derivation across pages (silent vector autosave)
    iPad->>Board: Tap "Hint ?" or "Submit"
    Board->>Board: Cluster vector strokes into S1..Sk & render focus.png + tutor.png
    Board-->>Tutor: Return intent, clusters_bbox, focus_png, tutor_png
    Tutor->>Board: annotate_region (target="S4", kind="warning", Socratic question)
    Board->>iPad: Draw non-destructive SVG callout around S4 + KaTeX hint banner
    iPad->>Board: Fix step & tap "Submit"
    Tutor->>LMCP: peek_grading_rubric & log_attempt_and_update_mastery
    LMCP-->>Tutor: Anti-inflation mastery check + FSRS-6 + FIRe credit update + ASCII bar
```

## Hierarchical spaced repetition (FSRS-6 + FIRe)

Treating multi-step proofs and derivations as isolated flashcards causes a review pileup of basic prerequisites. `fsrs_fire.py` pairs the 21-parameter **FSRS-6** forgetting curve with **Fractional Implicit Repetition (FIRe)** over weighted `encompasses` edges. Completing one advanced unassisted derivation trickles discounted stability updates down to the prerequisites it exercised, while prerequisite slips (`culprit_concepts`) target remediation only at the failed building block:

```mermaid
flowchart TD
    classDef explicit fill:#dcfce7,stroke:#15803d,color:#111,stroke-width:2px
    classDef implicit fill:#eff6ff,stroke:#2563eb,color:#111,stroke-width:1.6px

    ADV["Unassisted Review: Latent Variables, EM & ELBO (Grade: Good, S: 4.2d -> 11.8d)"]:::explicit
    MLE["Maximum Likelihood Estimation (FIRe weight 0.75 -> implicit S boost)"]:::implicit
    KL["KL Divergence & Gibbs Inequality (FIRe weight 0.80 -> implicit S boost)"]:::implicit
    LIK["Likelihood & Sufficiency (2-hop FIRe weight 0.64 -> implicit S boost)"]:::implicit
    RV["Random Variables & Moments (2-hop FIRe weight 0.40 -> implicit S boost)"]:::implicit
    TAY["Multivariable Taylor & Hessians (2-hop FIRe weight 0.41 -> implicit S boost)"]:::implicit

    ADV -->|"encompasses (w = 0.75)"| MLE
    ADV -->|"encompasses (w = 0.80)"| KL
    MLE -->|"encompasses (w = 0.85)"| LIK
    MLE -->|"encompasses (w = 0.55)"| TAY
    KL -->|"encompasses (w = 0.50)"| RV
```

## Installing

Needs Python 3.11 to 3.14 and [uv](https://docs.astral.sh/uv/) (`uv` will fetch a compatible Python automatically if your system Python is 3.15). Optional: `@mermaid-js/mermaid-cli` (`mmdc`) with Chrome or Chromium to compile `.mmd` maps into vector PDFs.

```bash
git clone https://github.com/Mkrolick/Learnings-Kit.git ~/Code/Learnings-Kit
cd ~/Code/Learnings-Kit
./install.sh
```

`./install.sh` does three things:

1. Creates `tools/.venv` with `uv sync` and verifies the symbolic `SymPy` proofs for the included `stat-ml-honors` unit.
2. Initializes `~/LearningsData/` (mode `0700`, kept outside Git so private textbooks, handwritten PNGs, and `state.db` stay off GitHub) and copies `templates/profile.template.yaml` to `state/profile.yaml` if you do not have one yet.
3. Detects which coding agents are installed on your machine (Claude Code, Codex CLI, Antigravity/Gemini CLI, OpenCode), backs up any config file it touches as `<file>.bak-learnings`, symlinks the three skills, and registers `learnings-mcp` and `studyboard-mcp`. Pass `--dry-run` to preview what it will touch without writing config files.

Open a new agent session after installing so the MCP servers attach.

## Using it from an agent

Once installed, talk to your agent in plain language from any directory (or inside `~/Code/Learnings-Kit`):

```text
Start today's learning session.
I have 45 minutes. What should I review and study?
Open StudyBoard and give me a derivation problem on Fisher information.
Teach me consistency of maximum likelihood estimation from first principles.
Give me an unassisted exam problem from Unit 04.
Generate an honors course in real analysis.
Build me a learning path to understand this research paper: ~/Downloads/paper.pdf
What am I missing compared to MIT Course 18 mathematics?
```

## Using StudyBoard v2 and the local explorer

Start the local server (or let `studyboard-mcp` start it automatically when an agent presents a problem):

```bash
~/Code/Learnings-Kit/bin/studyboard-server
```

It prints two local links gated by a random token stored in `~/StudyBoard/.token`:

- Whiteboard (open on an iPad on the same Wi-Fi or Tailscale network; use Safari -> Share -> Add to Home Screen for full-screen Pencil input): `http://<lan-ip>:8765/?t=<token>`
- Knowledge Explorer (pan/zoom DAG, offline KaTeX concept inspector, FSRS-6 + FIRe queue, university honors degree benchmarks, and an offline SVG QR code to pair your iPad): `http://127.0.0.1:8765/explorer?t=<token>`

On the iPad canvas:
- Apple Pencil draws with pressure sensitivity (palm rejection activates automatically once a Pencil stroke is seen).
- One finger pans, two fingers pinch-zoom, a two-finger tap undoes, and a three-finger tap redoes.
- Strokes autosave quietly in the background without interrupting your work. The tutor only inspects the board when you tap `Clarify ?`, `Hint ?`, or `Submit`, or when you ask it to look in chat.

## CLI commands

`./bin/learnings` (also linked to `~/bin/learnings` when `~/bin` exists) exposes the deterministic operations directly:

```bash
# Validate concept schemas and DAG acyclicity, sync SQLite, and regenerate maps/*.mmd
./bin/learnings sync

# Print your ASCII mastery map and Knowledge Space Theory outer fringe
./bin/learnings status

# Build a 45-minute FSRS-6 + FIRe compressed review and study plan
./bin/learnings review --minutes 45

# Ingest a local textbook PDF with printed-page offset calibration (pdf_page = printed_page + offset)
./bin/learnings ingest \
  --source-id wasserman-2004 \
  --path ~/Books/all-of-statistics.pdf \
  --title "All of Statistics" \
  --authors "Larry Wasserman" \
  --year 2004 \
  --offset 17

# Search ingested books by exact theorem/remark label or FTS5 Math-IR query
./bin/learnings search "Fisher information Cramer-Rao" --top-k 5
./bin/learnings search --label "Theorem 14.5"

# Compare your mastery against an honors university benchmark
./bin/learnings benchmark cmu-stat-ml-honors
./bin/learnings benchmark mit-18-mathematics

# Build a topologically ordered prerequisite learning path for a paper
./bin/learnings paper-path \
  --slug masked-diffusion \
  --title "Simplified and Generalized Masked Diffusion" \
  --concepts "machine_learning.probabilistic_models.latent_variables_em_vi,mathematics.statistics.mle"

# Compile Mermaid views (add --pdf when mmdc is installed)
./bin/learnings map --view personal-progress
```

## Included starter graph and honors course

The repository ships with:

- 31 canonical concept nodes across mathematics (foundations, calculus, linear algebra, probability, statistics, real analysis, optimization), physics (mechanics, electromagnetism, waves and relativity, quantum mechanics, statistical mechanics), computer science (algorithms, numerical methods), and machine learning (statistical learning theory, probabilistic models, deep learning, reinforcement learning).
- 4 university honors benchmark specs (`mit-18-mathematics`, `mit-8-physics`, `mit-6-3-computer-science`, `cmu-stat-ml-honors`).
- A starter course, `curricula/stat-ml-honors/` (*Honors Statistical Inference and Mathematical Foundations for Machine Learning*), with an 11-unit syllabus, Unit 00 diagnostic problems, and a complete Unit 04 (*Maximum Likelihood Estimation, Fisher Information, and Asymptotic Efficiency*) containing tiered exercises, an unseen exam problem, quarantined grading rubrics, and a symbolic `SymPy` verification script (`assessments/vault/stat-ml-honors/unit-04-verify.py`).

## Privacy and two-root storage

Keep your curriculum repository and your private study artifacts separate:

- This Git repository holds human-readable Markdown, YAML metadata, schemas, tools, generated `.mmd` diagrams, and a compact `state/mastery_snapshot.yaml`. Its `.gitignore` blocks private `*.pdf`, `*.epub`, `*.db`, and whiteboard `*.png` files (allowing only `docs/images/*.png`).
- `~/LearningsData/` (override with `LEARNINGS_DATA=/path/to/dir`) holds `state.db`, ingested private textbooks (`library/`), and raw handwritten whiteboard archives (`board/`). Back it up locally alongside your documents.

Architecture details, schemas, and FSRS-6 + FIRe equations are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Running tests

```bash
cd tools
uv run --extra dev pytest -v
uv run python ../assessments/vault/stat-ml-honors/unit-04-verify.py
```

## License

MIT. See [LICENSE](LICENSE).
