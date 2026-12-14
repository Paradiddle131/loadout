"""bin/check-refs and bin/check-plugins.sh against a scratch repo with one plugin."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[1]
SKILL = "---\nname: a\ndescription: Use when testing.\n---\nBody.\n"


def scratch(tmp: Path, skill: str = SKILL, skills: list[str] | None = None, note: str = "") -> Path:
    market = {"plugins": [{"name": "p", "source": "./", "skills": ["./skills/"] if skills is None else skills}]}
    files = {".claude-plugin/marketplace.json": json.dumps(market), "skills/a/SKILL.md": skill, "note.md": note}
    for name, text in files.items():
        (tmp / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp / name).write_text(text)
    (tmp / "bin").mkdir()
    for script in ("check-refs", "check-plugins.sh"):
        shutil.copy(BIN / script, tmp / "bin" / script)
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    subprocess.run(["git", "-C", str(tmp), "add", "-A"], check=True)
    return tmp


def run(tmp: Path, script: str) -> int:
    return subprocess.run([str(tmp / "bin" / script)], cwd=tmp, capture_output=True, text=True).returncode


@pytest.mark.parametrize(("name", "code"), [("a", 0), ("gone", 1)])
@pytest.mark.parametrize("article", ["the", "The"])
def test_check_refs_resolves_a_bare_skill_name(tmp_path: Path, article: str, name: str, code: int) -> None:
    assert run(scratch(tmp_path, note=f"{article} `{name}` skill."), "check-refs") == code


@pytest.mark.parametrize(
    ("skill", "skills", "code"),
    [
        (SKILL, None, 0),
        (SKILL.replace("name: a", "name: b"), None, 1),
        (SKILL.replace("description: Use when testing.", "description:"), None, 1),
        ("Body only.\n", None, 1),
        (SKILL, [], 1),
    ],
)
def test_check_plugins_refuses_a_broken_skill(tmp_path: Path, skill: str, skills: list[str] | None, code: int) -> None:
    assert run(scratch(tmp_path, skill, skills), "check-plugins.sh") == code


def test_check_plugins_refuses_a_skill_folder_without_its_file(tmp_path: Path) -> None:
    repo = scratch(tmp_path)
    (repo / "skills/b").mkdir()
    (repo / "skills/b/README.md").write_text("x\n")
    assert run(repo, "check-plugins.sh") == 1
