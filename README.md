# Learnings-Kit

A local-first education home base and iPad mathematical whiteboard for coding agents (Claude Code, Codex CLI, Antigravity/Gemini CLI, and OpenCode). It pairs a canonical cross-discipline knowledge graph, an honors curriculum generator, a strict 0-to-5 Socratic tutor, a hierarchical spaced-repetition engine (FSRS-6 + FIRe), and StudyBoard v2 (an Apple Pencil whiteboard with offline KaTeX and spatial stroke-cluster error highlighting).

## What is in here

| Piece | What it does | Where it lives |
|---|---|---|
| Knowledge graph | Canonical concept nodes shared across disciplines (`subjects/<discipline>/<area>/<slug>.md`) with typed edges (`requires`, `recommended`, `encompasses`, `applied_in`, `special_case_of`), JSON Schema validation, DAG cycle checks, and Knowledge Space Theory outer-fringe queries | `subjects/`, `schemas/`, `tools/learnings_tools/graph.py` |
| Student state and FSRS-6 + FIRe | Local SQLite database (`~/LearningsData/state.db`, WAL + FTS5) tracking 0-to-5 mastery across 6 cognitive dimensions (`conceptual`, `computational`, `derivation`, `proof`, `application`, `transfer`), misconceptions, append-only evidence logs, and FSRS-6 forgetting curves coupled with Fractional Implicit Repetition (FIRe) credit propagation down prerequisite graphs | `tools/learnings_tools/mastery.py`, `tools/learnings_tools/fsrs_fire.py` |
| StudyBoard v2 and Knowledge Explorer | Local Python server (`:8765`) serving an infinite-canvas iPad Apple Pencil whiteboard (`board.html`) with bundled offline KaTeX, `Clarify ?` / `Hint ?` / `Submit` controls, reference drawer, attempt history and stroke resume, deterministic `[S1..Sk]` stroke-cluster spatial annotations, offline QR pairing, and a browser graph explorer (`/explorer`) | `tools/learnings_tools/studyboard_daemon.py`, `tools/learnings_tools/rasterize.py`, `tools/learnings_tools/static/` |
| Math-IR textbook ingestion | Calibrates printed-page offsets (`pdf_page = printed_page + offset`), splits digital PDFs along theorem/definition/proof/exercise boundaries into FTS5 + LaTeX-token indexes, and renders 170-DPI page crops on demand for scanned textbooks | `tools/learnings_tools/ingest.py` |
| Quarantined solution vault | Keeps grading rubrics and symbolic verification scripts (`SymPy` / `NumPy`) out of normal tutoring context and blocks access automatically while an `Exam` attempt is open | `assessments/vault/`, `learnings-mcp` |
| Agent skills and MCP servers | Two stdio MCP servers (`learnings-mcp`, `studyboard-mcp`) and three portable skills (`learn`, `curriculum-architect`, `socratic-tutor`) installed across your coding agents | `skills/`, `bin/`, `tools/learnings_tools/installer.py` |

## Installing

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/). Optional: `@mermaid-js/mermaid-cli` (`mmdc`) with Chrome or Chromium if you want `.mmd` maps compiled to vector PDFs.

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
- When you submit, `rasterize.py` groups your vector strokes into numbered expression clusters (`S1`, `S2`, ...) and renders a grid-annotated `tutor.png` for the vision model while keeping your iPad canvas clean. When the tutor calls `annotate_region(target_cluster_or_label="S3", ...)`, the highlight box snaps to your actual stroke coordinates on a separate SVG overlay layer.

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

- This Git repository holds human-readable Markdown, YAML metadata, schemas, tools, generated `.mmd` diagrams, and a compact `state/mastery_snapshot.yaml`. Its `.gitignore` blocks `*.pdf`, `*.epub`, `*.png`, and `*.db`.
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
