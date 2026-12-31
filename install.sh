#!/usr/bin/env bash
# One-command installer for Learnings + StudyBoard v2.
# Installs the Python environment via uv, initializes ~/LearningsData, and registers
# the skills and MCP servers in Claude Code, Codex CLI, Antigravity/Gemini, and OpenCode.
set -euo pipefail

ROOT="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v uv >/dev/null 2>&1; then
  echo "error: uv is required (install via: curl -LsSf https://astral.sh/uv/install.sh | sh)" >&2
  exit 1
fi

chmod +x "$ROOT/bin/learnings" "$ROOT/bin/learnings-mcp" "$ROOT/bin/studyboard-server" "$ROOT/bin/studyboard-mcp"

echo "1/3 Syncing Python environment in $ROOT/tools..."
(cd "$ROOT/tools" && uv sync --extra dev)

echo "2/3 Initializing local database, starter profile, and knowledge graph..."
"$ROOT/bin/learnings" install-agents "$@"

echo "3/3 Running verification checks..."
"$ROOT/tools/.venv/bin/python" "$ROOT/assessments/vault/stat-ml-honors/unit-04-verify.py"

echo ""
echo "Done. Open a new coding-agent session to load learnings-mcp and studyboard-mcp,"
echo "or start the local StudyBoard v2 + Knowledge Explorer server directly with:"
echo "  $ROOT/bin/studyboard-server"
