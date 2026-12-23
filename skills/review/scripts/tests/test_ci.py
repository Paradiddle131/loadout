"""ci_wait.py and ci_report.py against throwaway git repos and a patched `gh`: nothing reaches GitHub."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
import ci_report  # noqa: E402
import ci_wait  # noqa: E402

ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **ID}).stdout.strip()


def commit(repo: Path, files: dict[str, str]) -> str:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "c")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    r = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    git(r, "remote", "add", "origin", "http://local_proxy@127.0.0.1:1234/git/example-owner/example-repo")
    monkeypatch.chdir(r)
    return r


def run(name: str, conclusion: str | None, started: str = "2000-01-01T00:00:00Z") -> dict:
    return {"id": 7, "name": name, "status": "completed" if conclusion else "in_progress", "conclusion": conclusion,
            "started_at": started, "completed_at": "2000-01-01T00:05:00Z" if conclusion else None,
            "html_url": "https://example.com/run", "app": {"slug": "github-actions"}}


def waiting(monkeypatch: pytest.MonkeyPatch, polls: list[list[dict]], required: set[str]) -> list[str]:
    asked: list[str] = []

    def gh(path: str) -> object:
        assert path.startswith("repos/example-owner/example-repo/"), path
        asked.append(path)
        if path.endswith("/check-runs?per_page=100"):
            return {"check_runs": polls.pop(0) if len(polls) > 1 else polls[0]}
        raise AssertionError(path)

    monkeypatch.setattr(ci_wait, "gh", gh)
    monkeypatch.setattr(ci_wait, "required", lambda repo: required)
    monkeypatch.setattr(ci_wait, "stopped", lambda repo, job: ["make: *** [Makefile:1: words] Error 1"])
    monkeypatch.setattr(ci_wait.time, "sleep", lambda s: None)
    return asked


def test_wait_holds_until_every_required_check_ends(repo: Path, monkeypatch: pytest.MonkeyPatch,
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    commit(repo, {"a": "1"})
    polls = [[run("lint", "success")], [run("check", "success")],
             [run("check", "success"), run("fast", "success"), run("report", None)]]
    asked = waiting(monkeypatch, polls, {"check", "fast"})
    monkeypatch.setattr(sys, "argv", ["ci_wait.py"])
    assert ci_wait.main() == 0
    assert len(asked) == 3, "it stopped before every required check ended, or polled on after"
    assert "check: success after 300 s" in capsys.readouterr().out


def test_wait_fails_on_a_failed_check_and_shows_where_it_stopped(repo: Path, monkeypatch: pytest.MonkeyPatch,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    commit(repo, {"a": "1"})
    waiting(monkeypatch, [[run("check", "failure")]], {"check"})
    monkeypatch.setattr(sys, "argv", ["ci_wait.py"])
    assert ci_wait.main() == 1
    assert "words] Error 1" in capsys.readouterr().out


def test_wait_ends_at_the_first_failed_job(repo: Path, monkeypatch: pytest.MonkeyPatch,
                                           capsys: pytest.CaptureFixture[str]) -> None:
    commit(repo, {"a": "1"})
    polls = [[run("gates", None), run("test", None)], [run("gates", "failure"), run("test", None)],
             [run("gates", "failure"), run("test", "success"), run("check", "success")]]
    asked = waiting(monkeypatch, [*polls], {"check"})
    monkeypatch.setattr(sys, "argv", ["ci_wait.py"])
    assert ci_wait.main() == 1 and len(asked) == 2
    assert "gates: failure" in capsys.readouterr().out
    waiting(monkeypatch, [*polls], {"check"})
    monkeypatch.setattr(sys, "argv", ["ci_wait.py", "--check", "check"])
    assert ci_wait.main() == 0, "a named check is the only one that counts"


def test_wait_reads_a_rerun_not_the_run_it_replaced(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commit(repo, {"a": "1"})
    rerun = [run("check", "failure"), run("check", "success", "2000-01-01T00:10:00Z")]
    waiting(monkeypatch, [rerun], {"check"})
    monkeypatch.setattr(sys, "argv", ["ci_wait.py"])
    assert ci_wait.main() == 0


def test_wait_gives_up_at_its_timeout(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commit(repo, {"a": "1"})
    waiting(monkeypatch, [[run("check", None)]], {"check"})
    monkeypatch.setattr(ci_wait.time, "monotonic", iter(range(0, 10**6, 100)).__next__)
    monkeypatch.setattr(sys, "argv", ["ci_wait.py", "--timeout", "250"])
    assert ci_wait.main() == 1


LOCK = '[[package]]\nname = "a"\nversion = "1.0"\n\n[[package]]\nname = "a"\nversion = "2.0"\n\n[[package]]\nname = "b"\nversion = "2.0"\n'


def test_report_measures_the_change_and_edits_its_own_comment(repo: Path, tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    base = commit(repo, {"src/m.py": "x = 1\n", "uv.lock": LOCK})
    commit(repo, {"src/m.py": "x = 1\ny = 2\n# a note\n",
                  "uv.lock": LOCK.replace('"1.0"', '"1.1"').replace('name = "b"\nversion = "2.0"', 'name = "b"\nversion = "2.1"') + '\n[[package]]\nname = "c"\nversion = "3"\n'})
    (tmp_path / "junit").mkdir()
    (tmp_path / "junit/1.xml").write_text(
        '<testsuites><testsuite><testcase classname="t" name="ok" time="2"/>'
        '<testcase classname="t" name="bad" time="1"><failure/></testcase>'
        '<testcase classname="t" name="skip" time="0"><skipped/></testcase></testsuite></testsuites>')
    comments: list[dict] = []
    sent: list[tuple[str, str]] = []

    def gh(*args: str) -> str:
        path = next(a for a in args if a.startswith("repos/"))
        if "/actions/runs/" in path:
            return json.dumps({"jobs": [run("check", "success")]})
        if path.endswith("/comments?per_page=100"):
            return json.dumps(comments)
        body = next(a for a in args if a.startswith("body="))[5:]
        sent.append((args[2], path))
        comments[:] = [{"id": 5, "body": body, "user": {"type": "Bot"}}]
        return "{}"

    monkeypatch.setattr(ci_report, "gh", gh)
    monkeypatch.setattr(ci_report, "main_junit", lambda repo: None)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example-owner/example-repo")
    monkeypatch.setenv("GITHUB_RUN_ID", "9")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(sys, "argv", ["ci_report.py", "--pr", "1", "--base", base, "--junit", str(tmp_path / "junit")])
    for _ in range(2):
        assert ci_report.main() == 0
    assert [m for m, _ in sent] == ["POST", "PATCH"], "a second run posted a second comment"
    text = comments[0]["body"]
    assert "3 tests over 1 runners: 1 passed, 1 failed, 1 skipped" in text and "Failed: `t::bad`" in text
    assert "| code_lines | 1 | 2 | +1 (+100.0%) |" in text
    assert "4 locked packages (+1): a 1.0, 2.0 → 1.1, 2.0; b 2.0 → 2.1; c — → 3" in text
