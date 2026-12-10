import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "trend.py"
sys.path.insert(0, str(SCRIPT.parent))
import trend  # noqa: E402


def test_measure_splits_code_prose_and_tests():
    src = '"""Module doc here."""\n# two words\nx = 1  # trailing note\n\ndef f():\n    """Say hi."""\n    return x\n'
    assert trend.measure("pkg/mod.py", src) == {"comment_words": 9, "code_lines": 3}
    assert trend.measure("tests/test_mod.py", "def test_a():\n    pass\n")["tests"] == 1
    assert trend.measure("skills/x/SKILL.md", "one two three") == {"rules_words": 3}
    assert trend.measure("README.md", "one two") == {"doc_words": 2}
    assert trend.measure("Makefile", ".PHONY: a\na: b\nb:\nX := 1\n") == {"checks": 2}


def commit(repo: Path, when: int, files: dict[str, str]) -> None:
    for name, text in files.items():
        (repo / name).write_text(text)
    env = {"GIT_AUTHOR_DATE": f"@{when} +0000", "GIT_COMMITTER_DATE": f"@{when} +0000", "HOME": str(repo),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com"}
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"at {when}"], cwd=repo, check=True, env=env)


def run(repo: Path, out: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo), "--json", str(out),
                           "--html", str(out.with_suffix(".html")), *extra], capture_output=True, text=True)


def test_regrowth_after_a_purge_turns_red_and_a_wider_allowance_clears_it(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    day = 86400
    commit(repo, 20_000 * day, {"a.py": "# " + "word " * 100 + "\nx = 1\n"})
    commit(repo, 20_001 * day, {"a.py": "# " + "word " * 10 + "\nx = 1\n"})  # the purge
    commit(repo, 20_002 * day, {"a.py": "# " + "word " * 13 + "\nx = 1\n"})  # +30% in a day

    done = run(repo, tmp_path / "t.json")
    assert done.returncode == 1, done.stdout + done.stderr
    data = json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]
    assert data["status"]["comment_words"] == {"now": 13, "low": [20_001 * day, 10], "grown": 30.0,
                                               "budget": 5.0, "allow": 5, "status": "red"}
    assert len(data["purges"]) == 1
    assert '"comment_words"' in (tmp_path / "t.html").read_text()

    assert run(repo, tmp_path / "t.json", "--allow", "comment_words=30").returncode == 0
