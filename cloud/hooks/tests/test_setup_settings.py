"""The settings step of `cloud/setup.sh`, run on its own against a scratch home."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

CLOUD = Path(__file__).resolve().parents[2]
SETUP = CLOUD / "setup.sh"
BLANK = {"commit": "", "pr": "", "sessionUrl": False}


def settings_step() -> str:
    """The Python heredoc that rewrites `~/.claude/settings.json`."""
    found = re.search(r"^python3 - \"\$CLOUD\" <<'EOF'\n(.*?)^EOF$", SETUP.read_text(), re.S | re.M)
    assert found and "settings.json" in found.group(1)
    return found.group(1)


def run(home: Path, settings: dict | None) -> dict:
    path = home / ".claude/settings.json"
    if settings is not None:
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(settings))
    env = {**os.environ, "HOME": str(home)}
    subprocess.run([sys.executable, "-c", settings_step(), str(CLOUD)], env=env, check=True)
    return json.loads(path.read_text())


def test_drops_the_blank_attribution_block_an_older_setup_wrote(tmp_path: Path) -> None:
    assert "attribution" not in run(tmp_path, {"attribution": BLANK})


def test_keeps_an_attribution_block_with_a_non_empty_commit_line(tmp_path: Path) -> None:
    mine = {"commit": "Made by hand"}
    assert run(tmp_path, {"attribution": mine})["attribution"] == mine


def test_writes_no_attribution_on_a_fresh_home(tmp_path: Path) -> None:
    assert "attribution" not in run(tmp_path, None)


def commands(settings: dict) -> list[str]:
    return [h["command"] for ms in settings["hooks"].values() for m in ms for h in m["hooks"]]


def test_registers_this_clones_hooks_once_and_drops_another_clones(tmp_path: Path) -> None:
    other = tmp_path / "other/cloud/hooks/merge-guard.py"
    other.parent.mkdir(parents=True)
    other.touch()
    stale = {"hooks": [{"type": "command", "command": f'python3 "{other}"'}]}
    theirs = {"hooks": [{"type": "command", "command": "echo mine"}]}
    first = run(tmp_path / "home", {"hooks": {"PreToolUse": [stale, theirs]}})
    assert run(tmp_path / "home", None) == first
    listed = json.loads((CLOUD / "hooks/settings-hooks.json").read_text().replace("${CLOUD}", str(CLOUD)))
    assert sorted(commands(first)) == sorted(commands(listed) + ["echo mine"])


def test_project_scope_code_graph_comes_and_goes_and_keeps_other_entries(tmp_path: Path) -> None:
    body = re.search(r"^mcp_here\(\) \{.*?^\}$", SETUP.read_text(), re.S | re.M)
    assert body
    local = tmp_path / ".claude/settings.local.json"
    local.parent.mkdir()
    local.write_text(json.dumps(theirs := {"permissions": {"allow": ["Bash(ls)"]}, "includeCoAuthoredBy": False}))
    (tmp_path / ".mcp.json").write_text('{"mcpServers": null}')
    run_it = lambda arg: subprocess.run(["bash", "-c", f"{body.group(0)}\nmcp_here {arg}"], check=True,
                                        env={**os.environ, "ROOT": "/c/loadout", "TOP": str(tmp_path)})
    run_it("on")
    run_it("on")
    server = {"command": "/c/loadout/cloud/codegraph.sh", "args": ["serve", "--mcp"]}
    assert json.loads((tmp_path / ".mcp.json").read_text()) == {"mcpServers": {"spannercg": server}}
    assert json.loads(local.read_text())["enabledMcpjsonServers"] == ["spannercg"]
    run_it("off")
    assert not (tmp_path / ".mcp.json").exists()
    assert json.loads(local.read_text()) == theirs


def test_rules_reach_home_and_the_clones_parent_but_never_through_a_link_to_someone_elses_file(tmp_path: Path) -> None:
    root = tmp_path / "clones/loadout"
    (root / "cloud").mkdir(parents=True)
    (root / "cloud/memory.sh").write_text((CLOUD / "memory.sh").read_text())
    theirs, parent = tmp_path / "mine.md", tmp_path / "clones/CLAUDE.md"
    theirs.write_text("mine\n")
    parent.symlink_to(theirs)
    memory = lambda: subprocess.run(["bash", str(root / "cloud/memory.sh")], check=True, capture_output=True,
                                    env={**os.environ, "HOME": str(tmp_path / "home")})
    memory()
    assert parent.is_symlink() and theirs.read_text() == "mine\n"
    parent.unlink()
    parent.symlink_to(tmp_path / "gone.md")  # a dangling link is replaced, never written through
    memory()
    memory()
    assert not (tmp_path / "gone.md").exists()
    for f in (parent, tmp_path / "home/.claude/CLAUDE.md"):
        assert f"@{root}/RULES.md" in f.read_text().splitlines()
