"""bin/check-word-budgets against a scratch repo."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "check-word-budgets"
ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def repo(tmp: Path, files: dict[str, str]) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp)], check=True)
    commit(tmp, files)
    return tmp


def commit(tmp: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (tmp / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp / name).write_text(text)
    env = {**os.environ, **ID}
    subprocess.run(["git", "-C", str(tmp), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(tmp), "commit", "-qm", "c"], check=True, env=env)


def check(tmp: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(CHECK), *args], cwd=tmp, capture_output=True, text=True)


def test_a_file_over_its_budget_fails_and_an_exact_line_beats_a_glob(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "3 docs/*.md\n5 docs/long.md\n", "docs/a.md": "one two three\n",
                        "docs/long.md": "one two three four five\n"})
    assert check(r).returncode == 0
    commit(r, {"docs/a.md": "one two three four\n"})
    done = check(r)
    assert done.returncode == 1 and "docs/a.md: 4 words, budget 3" in done.stderr


def test_a_budget_only_goes_down(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "5 a.md\n5 b.md\n", "a.md": "x\n", "b.md": "x\n"})
    base = subprocess.run(["git", "-C", str(r), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    commit(r, {".word-budgets": "4 a.md\n"})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "b.md: budget removed from 5" in done.stderr
    commit(r, {".word-budgets": "6 a.md\n5 b.md\n"})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "a.md: budget raised to 6 from 5" in done.stderr
    commit(r, {".word-budgets": "4 a.md\n5 b.md\n"})
    assert check(r, "--base", base).returncode == 0


def test_a_new_exact_line_or_a_deleted_file_cannot_lift_a_budget(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "3 docs/*.md\n", "docs/a.md": "x\n"})
    base = subprocess.run(["git", "-C", str(r), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    commit(r, {".word-budgets": "3 docs/*.md\n99 docs/a.md\n"})
    assert "raised to 99 from 3" in check(r, "--base", base).stderr
    (r / ".word-budgets").unlink()
    commit(r, {})
    assert "budget removed from 3" in check(r, "--base", base).stderr


def test_tighten_lowers_exact_budgets_to_the_file_and_leaves_globs(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "# note\n50 a.md\n5 b.md\n40 docs/*.md\n", "a.md": "w " * 21,
                        "b.md": "one two\n", "docs/c.md": "x\n"})
    assert check(r, "--tighten").returncode == 0
    assert (r / ".word-budgets").read_text() == "# note\n30 a.md\n5 b.md\n40 docs/*.md\n"
