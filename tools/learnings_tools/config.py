"""Central path and environment configuration for Learnings."""
from __future__ import annotations

import os
from pathlib import Path

ACADEMIC_LEVELS = (
    "survey",
    "foundational",
    "undergraduate",
    "honors",
    "graduate",
    "research",
)
LEVEL_RANK = {lvl: idx for idx, lvl in enumerate(ACADEMIC_LEVELS)}

DIMENSIONS = (
    "conceptual",
    "computational",
    "derivation",
    "proof",
    "application",
    "transfer",
)

KNOWLEDGE_TYPES = (
    "definition",
    "theorem",
    "proof",
    "derivation",
    "computational",
    "conceptual",
    "transfer",
    "research",
)

MODALITY_EST_MINUTES = {
    "definition": 2,
    "theorem": 3,
    "conceptual": 4,
    "computational": 7,
    "derivation": 10,
    "proof": 14,
    "transfer": 15,
    "research": 20,
}

DAG_EDGE_TYPES = ("requires", "encompasses", "part_of")
ALL_EDGE_TYPES = (
    "requires",
    "recommended",
    "encompasses",
    "related_to",
    "applied_in",
    "generalizes",
    "special_case_of",
    "part_of",
)


def toolkit_root() -> Path:
    """Root containing bin/ and tools/ (repo root in Learnings-Kit, scripts/learnings/ in Agent-Config)."""
    return Path(__file__).resolve().parents[2]


def skills_root() -> Path:
    """Directory containing learn/ and curriculum-architect/ skills."""
    tk = toolkit_root()
    if (tk / "skills" / "learn" / "SKILL.md").is_file():
        return (tk / "skills").resolve()
    parent_skills = tk.parents[1] / "skills"
    if (parent_skills / "learn" / "SKILL.md").is_file():
        return parent_skills.resolve()
    return (tk / "skills").resolve()


def repo_root() -> Path:
    env = os.environ.get("LEARNINGS_REPO")
    if env:
        return Path(env).expanduser().resolve()
    pkg_parent = toolkit_root()
    if (pkg_parent / "subjects").is_dir():
        return pkg_parent
    default_home_repo = Path.home() / "Code" / "Learnings"
    if (default_home_repo / "subjects").is_dir():
        return default_home_repo.resolve()
    bundled_workspace = pkg_parent / "workspace"
    if (bundled_workspace / "subjects").is_dir():
        return bundled_workspace.resolve()
    return default_home_repo.resolve()


def data_root() -> Path:
    env = os.environ.get("LEARNINGS_DATA")
    if env:
        p = Path(env).expanduser().resolve()
    else:
        p = Path.home() / "LearningsData"
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return data_root() / "state.db"


def library_dir() -> Path:
    p = data_root() / "library"
    p.mkdir(parents=True, exist_ok=True)
    return p


def board_data_dir() -> Path:
    p = data_root() / "board"
    (p / "active").mkdir(parents=True, exist_ok=True)
    (p / "attempts").mkdir(parents=True, exist_ok=True)
    return p


def legacy_studyboard_dir() -> Path:
    p = Path.home() / "StudyBoard"
    p.mkdir(parents=True, exist_ok=True)
    return p


def studyboard_port() -> int:
    return int(os.environ.get("STUDYBOARD_PORT", "8765"))
