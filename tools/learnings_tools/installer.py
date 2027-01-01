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


def _strip_json_comments(text: str) -> str:
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _extract_opencode_servers(mcp_obj: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for k, v in mcp_obj.items():
        if k not in ("servers", "timeout") and isinstance(v, dict):
            out[k] = v
    servers_val = mcp_obj.get("servers")
    if isinstance(servers_val, dict) and servers_val.get("type") not in ("local", "remote"):
        for k, v in servers_val.items():
            if isinstance(v, dict):
                out[k] = v
    return out


def install_into_agents(dry_run: bool = False, include_socratic_tutor: bool = True) -> dict[str, Any]:
    """Link skills and register learnings-mcp + studyboard-mcp across installed coding agents."""
    home = Path.home()
    bin_dir = toolkit_root() / "bin"
    sroot = skills_root()
    learnings_mcp_bin = str(bin_dir / "learnings-mcp")
    studyboard_mcp_bin = str(bin_dir / "studyboard-mcp")

    actions: list[str] = []
    warnings: list[str] = []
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

    # 5. OpenCode (~/.config/opencode/opencode.json or opencode.jsonc, V2 mcp.servers schema)
    oc_dir = home / ".config" / "opencode"
    oc_json = oc_dir / "opencode.json"
    oc_jsonc = oc_dir / "opencode.jsonc"
    if oc_dir.exists() or shutil.which("opencode"):
        cfg_path = oc_jsonc if (oc_jsonc.exists() and not oc_json.exists()) else oc_json
        text = cfg_path.read_text(encoding="utf-8") if cfg_path.exists() else ""
        parsed_oc: dict[str, Any] | None = None
        try:
            loaded = json.loads(text) if text.strip() else {"$schema": "https://opencode.ai/config.json"}
            if isinstance(loaded, dict):
                parsed_oc = loaded
            else:
                warnings.append(f"opencode: {cfg_path} root is not a JSON object; register learnings-mcp and studyboard-mcp manually")
        except ValueError:
            try:
                commentless = json.loads(_strip_json_comments(text))
                existing_in_jsonc = (
                    _extract_opencode_servers(commentless.get("mcp", {}))
                    if isinstance(commentless, dict) and isinstance(commentless.get("mcp"), dict)
                    else {}
                )
                missing_oc = [
                    k for k, spec in servers_stdio.items()
                    if existing_in_jsonc.get(k, {}).get("command") not in (spec["command"], [spec["command"]])
                ]
                if missing_oc:
                    warnings.append(
                        f"opencode: {cfg_path} contains JSONC comments (preserved); add {', '.join(missing_oc)} under mcp.servers manually"
                    )
            except ValueError as exc:
                warnings.append(f"opencode: {cfg_path} is not valid JSON/JSONC ({exc}); skipped OpenCode MCP registration")

        if parsed_oc is not None:
            mcp_block = parsed_oc.setdefault("mcp", {})
            if isinstance(mcp_block, dict):
                existing_all = _extract_opencode_servers(mcp_block)
                other_path = oc_jsonc if cfg_path == oc_json else oc_json
                if other_path.exists():
                    try:
                        other_cfg = json.loads(_strip_json_comments(other_path.read_text(encoding="utf-8")))
                        if isinstance(other_cfg, dict) and isinstance(other_cfg.get("mcp"), dict):
                            existing_all = {**_extract_opencode_servers(other_cfg["mcp"]), **existing_all}
                    except (OSError, ValueError):
                        pass
                servers = mcp_block.setdefault("servers", {})
                if isinstance(servers, dict) and servers.get("type") not in ("local", "remote"):
                    changed = False
                    for k, spec in servers_stdio.items():
                        cur_entry = existing_all.get(k, {})
                        if cur_entry.get("type") == "remote" or isinstance(cur_entry.get("url"), str):
                            warnings.append(
                                f"opencode: {cfg_path} already defines a remote server named {k}; left untouched"
                            )
                            continue
                        needs_timeout_migration = isinstance(cur_entry.get("timeout"), (int, float)) and not isinstance(
                            cur_entry.get("timeout"), bool
                        )
                        if (
                            cur_entry.get("command") != [spec["command"]]
                            or "enabled" in cur_entry
                            or needs_timeout_migration
                            or k in mcp_block
                        ):
                            # Retain only valid OpenCode V2 local-server schema keys
                            merged: dict[str, Any] = {}
                            if isinstance(cur_entry.get("cwd"), str):
                                merged["cwd"] = cur_entry["cwd"]
                            if isinstance(cur_entry.get("environment"), dict):
                                merged["environment"] = dict(cur_entry["environment"])
                            elif isinstance(cur_entry.get("env"), dict) and cur_entry["env"]:
                                merged["environment"] = dict(cur_entry["env"])
                            if isinstance(cur_entry.get("disabled"), bool):
                                merged["disabled"] = cur_entry["disabled"]
                            elif cur_entry.get("enabled") is False:
                                merged["disabled"] = True
                            # Map legacy V1 integer timeout (ms) deliberately to V2 `timeout.execution`; keep V2 dict form intact
                            raw_to = cur_entry.get("timeout")
                            if isinstance(raw_to, dict):
                                merged["timeout"] = dict(raw_to)
                            elif isinstance(raw_to, (int, float)) and not isinstance(raw_to, bool):
                                merged["timeout"] = {"execution": int(raw_to)}
                            merged["type"] = "local"
                            merged["command"] = [spec["command"]]
                            if k in mcp_block and k != "servers":
                                mcp_block.pop(k, None)
                            servers[k] = merged
                            changed = True
                            actions.append(f"opencode: register {k} in {cfg_path}")
                    if changed and not dry_run:
                        _atomic_write_json(cfg_path, parsed_oc)

    # 6. Codex CLI (`codex mcp list --json` + `codex mcp add`)
    codex_bin = shutil.which("codex")
    if codex_bin and (home / ".codex").exists():
        listed = subprocess.run([codex_bin, "mcp", "list", "--json"], capture_output=True, text=True, timeout=15, check=False)
        if listed.returncode != 0:
            err = (listed.stderr or listed.stdout).strip()
            raise RuntimeError(f"codex mcp list --json failed (rc={listed.returncode}): {err}")
        parsed_codex = json.loads(listed.stdout or "[]")
        existing_names = {str(item.get("name", "")) for item in parsed_codex if isinstance(item, dict)}
        codex_errors: list[str] = []
        for k, spec in servers_stdio.items():
            if k not in existing_names:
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

    result: dict[str, Any] = {
        "dry_run": dry_run,
        "actions": actions or (["incomplete: manual step required"] if warnings else ["already configured across detected agents"]),
    }
    if warnings:
        result["warnings"] = warnings
    return result
