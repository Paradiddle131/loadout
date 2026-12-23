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


def head(r: Path) -> str:
    return subprocess.run(["git", "-C", str(r), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def test_a_full_file_must_end_shorter_and_one_with_room_may_grow(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "50 full.md\n50 roomy.md\n", "full.md": "w " * 50, "roomy.md": "w " * 10})
    base = head(r)
    commit(r, {"full.md": "v " * 50, "roomy.md": "w " * 40})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "full.md: at its budget (50 of 50 words)" in done.stderr
    assert "roomy.md" not in done.stderr
    commit(r, {"full.md": "v " * 49})
    assert check(r, "--base", base).returncode == 0


def test_a_renamed_full_file_keeps_its_rule_and_a_new_one_only_its_budget(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "20 *.md\n", "a.md": "w\n" * 20})
    base = head(r)
    (r / "a.md").rename(r / "b.md")
    commit(r, {"b.md": "w\n" * 19 + "v\n", "new.md": "x " * 20})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "b.md: at its budget" in done.stderr and "new.md" not in done.stderr


COMMENTED = '"""Doc."""\n# one two three four five six\nx = 1\ny = 2\n'


def test_a_comment_budget_holds_new_files_and_stops_old_ones_getting_denser(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "100/100 *.py\n", "old.py": COMMENTED})
    base = head(r)
    commit(r, {"old.py": COMMENTED + "z = 3\n", "new.py": COMMENTED})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "new.py: 350 comment words per 100 code lines, budget 100" in done.stderr
    assert "old.py" not in done.stderr
    commit(r, {"old.py": COMMENTED.replace("five six", "five six seven"), "new.py": "x = 1\n"})
    done = check(r, "--base", base)
    assert done.returncode == 1 and "old.py: 400 comment words" in done.stderr and "new.py" not in done.stderr


def test_a_comment_budget_only_goes_down(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "50/100 *.py\n", "a.py": "x = 1\n"})
    base = head(r)
    commit(r, {".word-budgets": "60/100 *.py\n"})
    assert "a.py: comment budget raised to 60 from 50" in check(r, "--base", base).stderr


def test_a_block_pasted_a_third_time_is_refused_outside_tests(tmp_path: Path) -> None:
    first, second = "total = sum(row.amount for row in rows)", "print(f'{name} is open and owes {total:,.2f}')"
    block, call = f"{first}\n{second}\n", "case, log, audit = opened(run, warehouse, item)\n"
    r = repo(tmp_path, {".word-budgets": "9 a.md\n", "old.py": block * 3, "two.py": block})
    renamed = block.replace("total", "amount")
    base = head(r)
    commit(r, {"old.py": renamed * 3, "two.py": block * 2 + "".join(f"{call}{n}\n" for n in range(4)) + call * 4,
               "tests/test_a.py": block * 4, "tests/Makefile": f"a:\n{block}b:\n{block}c:\n{block}"})
    done = check(r, "--base", base)
    assert done.returncode == 0, f"edited old copies, a second one, a shared call and tests pass: {done.stderr}"
    commit(r, {"old.py": block * 4, "two.py": block * 3, "Makefile": f"a:\n{block}b:\n{block}c:\n{block}"})
    done = check(r, "--base", base)
    assert done.returncode == 1
    for name, n in (("old.py", 4), ("two.py", 3), ("Makefile", 3)):
        assert f"{name}: {n} copies of `{first} / {second}`" in done.stderr


def test_a_full_file_with_a_quoted_name_is_still_checked(tmp_path: Path) -> None:
    r = repo(tmp_path, {".word-budgets": "20 *.md\n", "é a.md": "w " * 20})
    base = head(r)
    commit(r, {"é a.md": "v " * 20})
    assert "é a.md: at its budget" in check(r, "--base", base).stderr


def test_nothing_to_check_against_is_refused(tmp_path: Path) -> None:
    outside = check(tmp_path)
    assert outside.returncode == 1 and "not in a git repo" in outside.stderr
    r = repo(tmp_path, {"a.md": "x\n"})
    assert "missing or holds no budget" in check(r).stderr
    commit(r, {".word-budgets": "# none yet\n"})
    empty = check(r)
    assert empty.returncode == 1 and "missing or holds no budget" in empty.stderr
    commit(r, {".word-budgets": "5 a.md\n"})
    assert check(r).returncode == 0
    lost = check(r, "--base", "no-such-ref")
    assert lost.returncode == 1 and "no-such-ref is not a commit" in lost.stderr
