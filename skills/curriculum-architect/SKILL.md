---
name: curriculum-architect
description: "Design rigorous honors- and graduate-level courses, ingest textbooks with calibrated printed-page offsets, author SymPy/Lean-verified unit problem banks, or build paper-comprehension learning paths in Learnings. Trigger when the user says 'generate a course in...', 'I want to develop a rigorous understanding of...', 'add this textbook to...', or 'build me a learning path to understand this paper'."
---

# Curriculum Architect: Honors Course, Textbook, and Paper-Path Builder

Build rigorous, non-duplicative academic curricula backed by `learnings-mcp`. Default target depth is `honors` (honors undergraduate extending into graduate material) unless the student asks for `survey`, `foundational`, `undergraduate`, `graduate`, or `research`.

## 6-step workflow

### Step 1: Audit existing mastery and define the objective
- Call `learnings-mcp.query_graph(query_type="outer_fringe")` and read `state/profile.yaml` + `state/mastery_snapshot.yaml` to see existing background.
- Ask clarifying questions only when the answer materially changes scope or track (such as measure-theoretic vs. non-measure-theoretic probability).

### Step 2: Research university honors benchmarks
- Benchmark against syllabi, problem sets, and exams from strong university sequences (MIT Course 18 / 8 / 6-3, CMU Statistics and ML core, Harvard Math 25 / Stat 110-210, Stanford, UChicago).
- Include essential topics a student might not know to request (regularity failures, counterexamples, numerical conditioning, identifiability).

### Step 3: Propose a curated resource spine
- Propose 2-4 complementary materials (primary spine, proof/exercise reference, optional open notes) and explain each resource's level, prerequisites, strengths/weaknesses, relevant chapters, and availability. Let the student review and supply local PDFs before finalizing.

### Step 4: Ingest and calibrate provenance
- For every local PDF supplied, calibrate its printed-page offset (`pdf_page = printed_page + offset`) and call `learnings-mcp.ingest_source_pdf(...)`.
- For scanned PDFs (`has_text_layer == false`), use `learnings-mcp.render_textbook_pages` to inspect the table of contents and target sections visually, caching verified transcriptions with `save_transcribed_chunk`.
- Never invent page numbers, theorem numbers, or exercise numbers. Un-ingested books stay `inspected_toc` or `catalog_only`.

### Step 5: Author canonical concept nodes (`subjects/`) without duplication
- Check existing files under `subjects/<discipline>/<area>/` first. Reuse and enrich canonical nodes (for example, `eigendecomposition.md` is shared by Linear Algebra, PCA, and Quantum Mechanics) instead of duplicating definitions inside courses.
- Define typed edges (`requires`, `recommended`, `encompasses` with FIRe weights $w \in (0,1]$, `applied_in`, `special_case_of`) and run `learnings-mcp.sync_graph()` to confirm zero schema errors or DAG cycles.

### Step 6: Generate the course and verified first unit (`curricula/`)
- Write `curricula/<course_id>/course.yaml` and `syllabus.md` with the full course outline upfront.
- Develop the initial unit in full depth using the 3-file student bundle (`unit.yaml`, `guide.md`, `problems.md` with `diagnostic`, `practice`, and `unseen_assessment` pools) plus quarantined solutions and an executable verification script (`assessments/vault/<course_id>/unit-XX-verify.py` using `SymPy`/`NumPy` or Lean 4).
- Execute the verification script, run `learnings-mcp.sync_graph()`, and compile the course Mermaid map (`query_graph(query_type="course", target="<course_id>")`).

## Paper-to-learning-path mode
When given a research paper, identify its mathematical and technical prerequisites and call `learnings-mcp.build_paper_path(...)` to ingest the PDF, compute transitive prerequisite gaps against the student's mastery record, and scaffold a topologically ordered mini-curriculum under `curricula/papers/<paper_slug>/`.

## Math formatting across surfaces
Keep full standard KaTeX/LaTeX (`$...$` and `$$...$$`, such as `$\mathbb{E}[X \mid Y]$`) in all Markdown files written to disk (`subjects/`, `curricula/`, `assessments/`) and in StudyBoard MCP calls. When talking to the student in terminal chat, write inline math in plain Unicode (`𝔼[X | Y]`, `Y = X²`, `θ̂ₙ →ᵖ θ₀`) and never emit `\(...\)` or inline `$...$` backslash commands.
