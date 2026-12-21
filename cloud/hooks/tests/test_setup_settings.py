"""The settings step of `cloud/setup.sh`, run on its own against a scratch home."""

from __future__ import annotations

import json
import os
import re
import shutil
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



def test_rules_text_reaches_the_clones_parent_but_never_through_a_link_to_someone_elses_file(tmp_path: Path) -> None:
    root, home = tmp_path / "clones/loadout", tmp_path / "home/.claude/CLAUDE.md"
    (root / "cloud").mkdir(parents=True)
    for part in ("RULES.md", "FEEDBACK.md", "cloud/CLAUDE.md"):
        (root / part).write_text(f"text of {part}\n")
    (root / "cloud/memory.sh").write_text((CLOUD / "memory.sh").read_text())
    theirs, parent = tmp_path / "mine.md", tmp_path / "clones/CLAUDE.md"
    theirs.write_text("mine\n")
    parent.symlink_to(theirs)
    home.parent.mkdir(parents=True)
    home.write_text("<!-- Written by /old/cloud/memory.sh; regenerated every session. -->\n@/old/RULES.md\n")
    memory = lambda: subprocess.run(["bash", str(root / "cloud/memory.sh")], check=True, capture_output=True,
                                    env={**os.environ, "HOME": str(tmp_path / "home")})
    memory()
    assert parent.is_symlink() and theirs.read_text() == "mine\n"
    assert not home.exists()  # an older setup's import file goes: the parent's file replaces it
    parent.unlink()
    parent.symlink_to(tmp_path / "gone.md")  # a dangling link is replaced, never written through
    memory()
    memory()
    assert not (tmp_path / "gone.md").exists()
    lines = parent.read_text().splitlines()
    assert {"text of RULES.md", "text of FEEDBACK.md", "text of cloud/CLAUDE.md"} <= set(lines)
    assert not [line for line in lines if line.startswith("@")]
    home.write_text("my own\n")
    memory()
    assert home.read_text() == "my own\n"


def test_the_code_graph_tools_own_agent_block_reaches_the_clones_parent_only_where_a_clone_opts_in(tmp_path: Path) -> None:
    root, bin_dir = tmp_path / "clones/loadout", tmp_path / "pkg/dist/bin"
    (root / "cloud").mkdir(parents=True)
    for part in ("RULES.md", "FEEDBACK.md", "cloud/CLAUDE.md"):
        (root / part).write_text(f"text of {part}\n")
    (root / "cloud/memory.sh").write_text((CLOUD / "memory.sh").read_text())
    (tmp_path / "pkg/dist/installer").mkdir(parents=True)
    (tmp_path / "pkg/dist/installer/instructions-template.js").write_text('exports.SPANNERCG_INSTRUCTIONS_BLOCK = "run `spannercg explore x` first";\n')
    bin_dir.mkdir()
    (bin_dir / "spannercg").write_text("#!/bin/sh\n")
    (bin_dir / "spannercg").chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    parent = tmp_path / "clones/CLAUDE.md"
    memory = lambda: subprocess.run(["bash", str(root / "cloud/memory.sh")], check=True, capture_output=True, env=env)
    memory()
    assert "explore x" not in parent.read_text()
    (tmp_path / "clones/app").mkdir()
    (tmp_path / "clones/app/spannercg.json").write_text("{}\n")
    memory()
    assert f"run `{root}/cloud/codegraph.sh explore x` first" in parent.read_text().splitlines()  # kept local
    tools = tmp_path / "tools"  # neither node nor spannercg: the rules still come, without the block
    tools.mkdir()
    for name in ("dirname", "ls", "readlink", "cat", "head", "grep", "rm", "sed", "git"):
        (tools / name).symlink_to(shutil.which(name))
    subprocess.run([shutil.which("bash"), str(root / "cloud/memory.sh")], check=True, capture_output=True, env={**env, "PATH": str(tools)})
    assert "text of RULES.md" in parent.read_text() and "explore x" not in parent.read_text()
