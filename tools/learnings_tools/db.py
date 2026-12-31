"""SQLite 3.53+ WAL + FTS5 persistence layer and schema migration manager."""
from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import db_path

SCHEMA_VERSION = 1

DDL_V1 = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version         INTEGER PRIMARY KEY,
    applied_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS concepts (
    concept_id      TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    aliases_json    TEXT NOT NULL DEFAULT '[]',
    discipline      TEXT NOT NULL,
    area            TEXT NOT NULL,
    file_path       TEXT NOT NULL,
    default_level   TEXT NOT NULL,
    levels_json     TEXT NOT NULL,
    dimensions_json TEXT NOT NULL,
    knowledge_json  TEXT NOT NULL,
    summary_md      TEXT NOT NULL DEFAULT '',
    content_hash    TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS concept_aliases (
    alias           TEXT PRIMARY KEY,
    concept_id      TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concept_edges (
    source_id       TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    target_id       TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    rel_type        TEXT NOT NULL CHECK (rel_type IN (
                        'requires', 'recommended', 'encompasses',
                        'related_to', 'applied_in', 'generalizes',
                        'special_case_of', 'part_of'
                    )),
    weight          REAL NOT NULL DEFAULT 1.0,
    min_level       TEXT,
    min_mastery     INTEGER,
    PRIMARY KEY (source_id, target_id, rel_type)
);

CREATE TABLE IF NOT EXISTS student_mastery (
    concept_id              TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    academic_level          TEXT NOT NULL CHECK (academic_level IN (
                                'survey', 'foundational', 'undergraduate',
                                'honors', 'graduate', 'research'
                            )),
    status                  TEXT NOT NULL DEFAULT 'unexplored' CHECK (status IN (
                                'unexplored', 'interested', 'planned',
                                'active', 'assessed', 'deferred'
                            )),
    current_mastery         INTEGER NOT NULL DEFAULT 0 CHECK (current_mastery BETWEEN 0 AND 5),
    peak_mastery            INTEGER NOT NULL DEFAULT 0 CHECK (peak_mastery BETWEEN 0 AND 5),
    target_mastery          INTEGER NOT NULL DEFAULT 4 CHECK (target_mastery BETWEEN 1 AND 5),
    confidence              REAL NOT NULL DEFAULT 0.0 CHECK (confidence BETWEEN 0.0 AND 1.0),
    dim_conceptual          INTEGER CHECK (dim_conceptual BETWEEN 0 AND 5),
    dim_computational       INTEGER CHECK (dim_computational BETWEEN 0 AND 5),
    dim_derivation          INTEGER CHECK (dim_derivation BETWEEN 0 AND 5),
    dim_proof               INTEGER CHECK (dim_proof BETWEEN 0 AND 5),
    dim_application         INTEGER CHECK (dim_application BETWEEN 0 AND 5),
    dim_transfer            INTEGER CHECK (dim_transfer BETWEEN 0 AND 5),
    total_attempts          INTEGER NOT NULL DEFAULT 0,
    independent_successes   INTEGER NOT NULL DEFAULT 0,
    assisted_successes      INTEGER NOT NULL DEFAULT 0,
    unsuccessful_attempts   INTEGER NOT NULL DEFAULT 0,
    notes                   TEXT NOT NULL DEFAULT '',
    first_studied_at        TEXT,
    last_studied_at         TEXT,
    last_independent_at     TEXT,
    PRIMARY KEY (concept_id, academic_level)
);

CREATE TABLE IF NOT EXISTS misconceptions (
    misconception_id    TEXT PRIMARY KEY,
    concept_id          TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    description         TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'resolved', 'recurring')),
    occurrences         INTEGER NOT NULL DEFAULT 1,
    first_seen_at       TEXT NOT NULL,
    last_seen_at        TEXT NOT NULL,
    resolved_evidence   TEXT
);

CREATE TABLE IF NOT EXISTS fsrs_schedules (
    schedule_id         TEXT PRIMARY KEY,
    concept_id          TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    academic_level      TEXT NOT NULL,
    knowledge_type      TEXT NOT NULL CHECK (knowledge_type IN (
                            'definition', 'theorem', 'proof', 'derivation',
                            'computational', 'conceptual', 'transfer', 'research'
                        )),
    stability           REAL NOT NULL,
    difficulty          REAL NOT NULL,
    last_review_at      TEXT NOT NULL,
    due_at              TEXT NOT NULL,
    implicit_credit_acc REAL NOT NULL DEFAULT 0.0,
    reps                INTEGER NOT NULL DEFAULT 0,
    lapses              INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id          TEXT PRIMARY KEY,
    agent_client        TEXT NOT NULL DEFAULT 'cli',
    course_id           TEXT,
    unit_id             TEXT,
    mode                TEXT NOT NULL DEFAULT 'learn',
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'checkpointed', 'completed')),
    turn_count          INTEGER NOT NULL DEFAULT 0,
    checkpoint_yaml     TEXT NOT NULL DEFAULT '{}',
    started_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS problems (
    problem_id          TEXT PRIMARY KEY,
    course_id           TEXT,
    unit_id             TEXT,
    tier                TEXT NOT NULL CHECK (tier IN ('foundational', 'intermediate', 'advanced', 'challenge', 'exam')),
    pool                TEXT NOT NULL CHECK (pool IN ('practice', 'diagnostic', 'unseen_assessment')),
    concepts_json       TEXT NOT NULL DEFAULT '[]',
    dimensions_json     TEXT NOT NULL DEFAULT '[]',
    prompt_md           TEXT NOT NULL,
    verified_by         TEXT,
    times_presented     INTEGER NOT NULL DEFAULT 0,
    first_seen_at       TEXT
);

CREATE TABLE IF NOT EXISTS problem_attempts (
    attempt_id          TEXT PRIMARY KEY,
    session_id          TEXT REFERENCES sessions(session_id),
    problem_id          TEXT NOT NULL REFERENCES problems(problem_id),
    mode                TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('in_progress', 'completed', 'abandoned')),
    assistance_level    TEXT NOT NULL CHECK (assistance_level IN (
                            'none', 'clarification', 'minor_hint', 'major_hint', 'walkthrough'
                        )),
    outcome             TEXT NOT NULL CHECK (outcome IN ('pending', 'correct', 'partial', 'incorrect', 'abandoned')),
    score_fraction      REAL CHECK (score_fraction BETWEEN 0.0 AND 1.0),
    error_categories    TEXT NOT NULL DEFAULT '[]',
    culprit_concepts    TEXT NOT NULL DEFAULT '[]',
    board_archive_dir   TEXT,
    latex_transcript    TEXT,
    started_at          TEXT NOT NULL,
    completed_at        TEXT
);

CREATE TABLE IF NOT EXISTS evidence_log (
    evidence_id         TEXT PRIMARY KEY,
    concept_id          TEXT NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
    academic_level      TEXT NOT NULL,
    attempt_id          TEXT REFERENCES problem_attempts(attempt_id),
    session_id          TEXT REFERENCES sessions(session_id),
    dimension           TEXT,
    old_mastery         INTEGER NOT NULL,
    new_mastery         INTEGER NOT NULL,
    fsrs_grade          INTEGER CHECK (fsrs_grade IN (1, 2, 3, 4)),
    rationale           TEXT NOT NULL,
    is_user_override    INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vault_audit_log (
    audit_id            TEXT PRIMARY KEY,
    problem_id          TEXT NOT NULL,
    session_id          TEXT,
    reason              TEXT NOT NULL,
    allowed             INTEGER NOT NULL,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS doc_sources (
    source_id           TEXT PRIMARY KEY,
    title               TEXT NOT NULL,
    authors             TEXT NOT NULL DEFAULT '',
    year                INTEGER,
    format              TEXT NOT NULL,
    provenance_tier     TEXT NOT NULL CHECK (provenance_tier IN ('inspected_full', 'inspected_toc', 'catalog_only')),
    has_text_layer      INTEGER NOT NULL DEFAULT 1,
    total_pdf_pages     INTEGER,
    sha256              TEXT,
    local_path          TEXT,
    page_offset         INTEGER NOT NULL DEFAULT 0,
    academic_level      TEXT,
    notes               TEXT NOT NULL DEFAULT '',
    ingested_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS doc_chunks (
    chunk_id            TEXT PRIMARY KEY,
    source_id           TEXT NOT NULL REFERENCES doc_sources(source_id) ON DELETE CASCADE,
    chunk_type          TEXT NOT NULL CHECK (chunk_type IN (
                            'definition', 'theorem', 'lemma', 'proposition', 'corollary',
                            'proof', 'example', 'exercise', 'remark', 'toc_entry', 'prose'
                        )),
    label_number        TEXT,
    chapter             TEXT,
    section             TEXT,
    printed_page_start  INTEGER,
    printed_page_end    INTEGER,
    pdf_page_start      INTEGER,
    pdf_page_end        INTEGER,
    content_md          TEXT NOT NULL,
    latex_tokens        TEXT NOT NULL DEFAULT ''
);

CREATE VIRTUAL TABLE IF NOT EXISTS doc_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    source_id UNINDEXED,
    label_number,
    chapter,
    section,
    content_md,
    latex_tokens,
    tokenize = "unicode61 tokenchars '\\_^'"
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@contextlib.contextmanager
def connect(custom_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = custom_path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=15.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode = WAL;")
    con.execute("PRAGMA foreign_keys = ON;")
    con.execute("PRAGMA busy_timeout = 10000;")
    init_schema(con)
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_schema(con: sqlite3.Connection) -> None:
    cur = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if cur is not None:
        ver = con.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()["v"]
        if ver and ver >= SCHEMA_VERSION:
            return
    con.executescript(DDL_V1)
    con.execute(
        "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
        (SCHEMA_VERSION, now_iso()),
    )
    con.commit()
