"""Cross-agent installer (`learnings init` & `learnings install-agents`) for Claude Code, Codex, Antigravity/Gemini, and OpenCode."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import data_root, repo_root, skills_root, toolkit_root
from .db import connect
from .graph import generate_mermaid_map, sync_graph_to_db
from .mastery import export_mastery_snapshot


def initialize_workspace(force_profile: bool = False) -> dict[str, Any]:
    """Initialize ~/LearningsData (or $LEARNINGS_DATA), starter profile.yaml, SQLite DB, and Mermaid maps."""
    rroot = repo_root()
    droot = data_root()
    for sub in ("library", "board/active", "board/attempts", "exports"):
        (droot / sub).mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(droot, 0o700)
    except OSError:
        pass

    prof = rroot / "state" / "profile.yaml"
    tmpl = rroot / "templates" / "profile.template.yaml"
    prof.parent.mkdir(parents=True, exist_ok=True)
    created_profile = False
    if (not prof.exists() or force_profile) and tmpl.exists():
        shutil.copy2(tmpl, prof)
        created_profile = True

    with connect() as con:
        stats = sync_graph_to_db(con)
        generate_mermaid_map(con, view="global", render_pdf=False)
        generate_mermaid_map(con, view="personal-progress", render_pdf=False)
        snap = export_mastery_snapshot(con)

    return {
        "repo_root": str(rroot),
        "data_root": str(droot),
        "created_profile": created_profile,
        "graph_synced": stats,
        "mastery_snapshot": str(snap),
    }


def _backup_once(path: Path) -> None:
    bak = path.with_name(path.name + ".bak-learnings")
    if path.exists() and not bak.exists():
        shutil.copy2(path, bak)


def _atomic_write_json(path: Path, data: dict[str, Any], default_mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = (path.stat().st_mode & 0o777) if path.exists() else default_mode
    _backup_once(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            os.fchmod(fd, mode)
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def install_into_agents(dry_run: bool = False, include_socratic_tutor: bool = True) -> dict[str, Any]:
    """Link skills and register learnings-mcp + studyboard-mcp across installed coding agents."""
    home = Path.home()
    bin_dir = toolkit_root() / "bin"
    sroot = skills_root()
    learnings_mcp_bin = str(bin_dir / "learnings-mcp")
    studyboard_mcp_bin = str(bin_dir / "studyboard-mcp")

    actions: list[str] = []
    skill_names = ["learn", "curriculum-architect"]
    if include_socratic_tutor and (sroot / "socratic-tutor" / "SKILL.md").exists():
        skill_names.append("socratic-tutor")

    # 1. Link skills into ~/.claude/skills and ~/.agents/skills (leaving pre-existing non-Learnings skills intact)
    for dest_root in (home / ".claude" / "skills", home / ".agents" / "skills"):
        if not dry_run:
            dest_root.mkdir(parents=True, exist_ok=True)
        for sname in skill_names:
            src = (sroot / sname).resolve()
            if not (src / "SKILL.md").is_file():
                continue
            dst = dest_root / sname
            if dst.is_symlink() and dst.resolve() == src:
                continue
            if dst.exists() or dst.is_symlink():
                # Never clobber an existing custom/pinned skill (e.g. Jane Street socratic-tutor clone)
                actions.append(f"skip existing skill {dst} (already present)")
                continue
            actions.append(f"link skill {dst} -> {src}")
            if not dry_run:
                dst.symlink_to(src)

    # 2. Link CLIs into ~/bin/{learnings,studyboard-server} if ~/bin exists
    user_bin = home / "bin"
    if user_bin.is_dir():
        for cli_name in ("learnings", "studyboard-server"):
            cli_dst = user_bin / cli_name
            cli_src = bin_dir / cli_name
            if not cli_src.exists():
                continue
            if cli_dst.is_symlink() and cli_dst.resolve() == cli_src.resolve():
                continue
            if cli_dst.exists() or cli_dst.is_symlink():
                actions.append(f"skip existing CLI {cli_dst} (already present)")
                continue
            actions.append(f"link CLI {cli_dst} -> {cli_src}")
            if not dry_run:
                cli_dst.symlink_to(cli_src)

    servers_stdio = {
        "learnings-mcp": {"type": "stdio", "command": learnings_mcp_bin, "args": [], "env": {}},
        "studyboard-mcp": {"type": "stdio", "command": studyboard_mcp_bin, "args": [], "env": {}},
    }

    # 3. Claude Code (~/.claude.json)
    claude_json = home / ".claude.json"
    if claude_json.exists() or shutil.which("claude"):
        data = json.loads(claude_json.read_text(encoding="utf-8")) if claude_json.exists() else {}
        mcps = data.setdefault("mcpServers", {})
        changed = False
        for k, spec in servers_stdio.items():
            if mcps.get(k, {}).get("command") != spec["command"]:
                mcps[k] = spec
                changed = True
                actions.append(f"claude: register {k} in {claude_json}")
        if changed and not dry_run:
            _atomic_write_json(claude_json, data)

    # 4. Antigravity / Gemini (~/.gemini/config/mcp_config.json)
    agy_dir = home / ".gemini" / "antigravity-cli"
    agy_mcp = home / ".gemini" / "config" / "mcp_config.json"
    if agy_dir.exists() or agy_mcp.exists() or shutil.which("agy"):
        data = json.loads(agy_mcp.read_text(encoding="utf-8")) if agy_mcp.exists() else {}
        mcps = data.setdefault("mcpServers", {})
        changed = False
        for k, spec in servers_stdio.items():
            agy_spec = {"command": spec["command"], "args": []}
            if mcps.get(k, {}).get("command") != spec["command"]:
                mcps[k] = agy_spec
                changed = True
                actions.append(f"antigravity: register {k} in {agy_mcp}")
        if changed and not dry_run:
            _atomic_write_json(agy_mcp, data)

    # 5. OpenCode (~/.config/opencode/opencode.json)
    oc_dir = home / ".config" / "opencode"
    oc_json = oc_dir / "opencode.json"
    if oc_dir.exists() or shutil.which("opencode"):
        if oc_json.exists() or not (oc_dir / "opencode.jsonc").exists():
            data = json.loads(oc_json.read_text(encoding="utf-8")) if oc_json.exists() else {}
            mcp_block = data.setdefault("mcp", {})
            servers = mcp_block.setdefault("servers", {}) if "servers" in mcp_block or not mcp_block else mcp_block
            changed = False
            for k, spec in servers_stdio.items():
                oc_spec = {"type": "local", "command": [spec["command"]], "enabled": True}
                cur_cmd = servers.get(k, {}).get("command")
                if cur_cmd not in (spec["command"], [spec["command"]]):
                    servers[k] = oc_spec
                    changed = True
                    actions.append(f"opencode: register {k} in {oc_json}")
            if changed and not dry_run:
                _atomic_write_json(oc_json, data)

    # 6. Codex CLI (`codex mcp add`)
    codex_bin = shutil.which("codex")
    if codex_bin and (home / ".codex").exists():
        listed = subprocess.run([codex_bin, "mcp", "list"], capture_output=True, text=True, timeout=15, check=False)
        if listed.returncode != 0:
            err = (listed.stderr or listed.stdout).strip()
            raise RuntimeError(f"codex mcp list failed (rc={listed.returncode}): {err}")
        existing_out = listed.stdout
        codex_errors: list[str] = []
        for k, spec in servers_stdio.items():
            if k not in existing_out:
                if dry_run:
                    actions.append(f"codex: codex mcp add {k} -- {spec['command']}")
                else:
                    proc = subprocess.run(
                        [codex_bin, "mcp", "add", k, "--", spec["command"]],
                        capture_output=True,
                        text=True,
                        timeout=20,
                        check=False,
                    )
                    if proc.returncode == 0:
                        actions.append(f"codex: codex mcp add {k} -- {spec['command']}")
                    else:
                        err = (proc.stderr or proc.stdout).strip()
                        codex_errors.append(f"{k} (rc={proc.returncode}): {err}")
        if codex_errors:
            raise RuntimeError("codex mcp add failed for " + "; ".join(codex_errors))

    return {"dry_run": dry_run, "actions": actions or ["already configured across detected agents"]}
