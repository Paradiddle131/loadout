"""save-work.sh's secret scan and session-start.sh's GCP opt-out and code-graph index, in throwaway trees.

Run: uvx --from pytest==8.4.2 pytest -q cloud/hooks/tests
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import string
import subprocess
import time
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent
UVX = shutil.which("uvx")
GITLEAKS = shutil.which("gitleaks") or (str(Path.home() / ".local/bin/gitleaks")
                                        if (Path.home() / ".local/bin/gitleaks").exists() else None)
SHELLCHECK_PY_VERSION = "0.11.0.1"
ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True,
                          env={**os.environ, **ID}).stdout.strip()


def test_hook_scripts_parse() -> None:
    for name in ("save-work.sh", "session-start.sh"):
        subprocess.run(["bash", "-n", str(HOOKS / name)], check=True)


@pytest.mark.skipif(UVX is None, reason="uvx not installed")
def test_hook_scripts_shellcheck_clean() -> None:
    assert UVX
    done = subprocess.run(
        [UVX, "--from", f"shellcheck-py=={SHELLCHECK_PY_VERSION}", "shellcheck", "-S", "warning",
         str(HOOKS / "save-work.sh"), str(HOOKS / "session-start.sh")],
        capture_output=True, text=True, timeout=240,
    )
    assert done.returncode == 0, done.stdout + done.stderr


# save-work.sh


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    roots = tmp_path / "roots"
    r = roots / "work"
    r.mkdir(parents=True)
    git(r, "init", "-q", "-b", "feature")
    git(r, "remote", "add", "origin", str(remote))
    (r / "a.txt").write_text("a\n")
    git(r, "add", ".")
    git(r, "commit", "-qm", "init")
    git(r, "push", "-q", "origin", "feature")
    return r


def save(clone: Path, tmp_path: Path, gitleaks: str | None, **extra: str) -> subprocess.CompletedProcess[str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    if gitleaks:
        (bin_dir / "gitleaks").unlink(missing_ok=True)
        (bin_dir / "gitleaks").symlink_to(gitleaks)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env = {**os.environ, **ID, "HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin",
           "SAVE_WORK_ROOTS": str(clone.parent), "CLAUDE_CODE_SESSION_ID": "sess1234", **extra}
    return subprocess.run(["bash", str(HOOKS / "save-work.sh"), "--now"], env=env, capture_output=True,
                          text=True, timeout=120, stdin=subprocess.DEVNULL)


def wip_refs(clone: Path) -> str:
    return git(clone, "ls-remote", "origin", "refs/heads/claude/wip/*")


def fake_gitleaks(tmp_path: Path, code: int) -> str:
    p = tmp_path / f"fake-gitleaks-{code}"
    p.write_text(f"#!/bin/sh\necho 'Finding: REDACTED'\nexit {code}\n")
    p.chmod(0o755)
    return str(p)


def test_save_work_pushes_clean_work(clone: Path, tmp_path: Path) -> None:
    (clone / "a.txt").write_text("changed\n")
    done = save(clone, tmp_path, fake_gitleaks(tmp_path, 0))
    assert done.returncode == 0
    assert "claude/wip/feature-sess1234" in wip_refs(clone)


@pytest.mark.parametrize("code", [3, 1])
def test_save_work_skips_the_push_on_a_finding_or_a_failed_scan(clone: Path, tmp_path: Path,
                                                                code: int) -> None:
    (clone / "a.txt").write_text("changed\n")
    done = save(clone, tmp_path, fake_gitleaks(tmp_path, code))
    assert done.returncode == 0
    assert wip_refs(clone) == ""
    assert "SKIPPED" in done.stderr
    assert "SKIPPED" in (tmp_path / "home/.claude/save-work.log").read_text()


@pytest.mark.skipif(GITLEAKS is None, reason="gitleaks not installed")
def test_save_work_real_scan_finds_a_planted_token(clone: Path, tmp_path: Path) -> None:
    assert GITLEAKS
    # Built at run time, so no secret sits in this file; random, so it has a real token's entropy.
    token = "ghp_" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(36))
    (clone / "config.txt").write_text(f"token = {token}\n")
    done = save(clone, tmp_path, GITLEAKS)
    assert wip_refs(clone) == "", done.stderr
    assert "gitleaks found a secret" in done.stderr
    assert token not in (tmp_path / "home/.claude/save-work.log").read_text()
    (clone / "config.txt").write_text("nothing here\n")
    save(clone, tmp_path, GITLEAKS)
    assert "claude/wip/feature-sess1234" in wip_refs(clone)


def friction_world(tmp_path: Path, gh: str) -> Path:
    """A stub `gh` and a friction log holding one refusal; the log's path."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "gh").write_text(f"#!/bin/sh\n{gh}\n")
    (bin_dir / "gh").chmod(0o755)
    log = tmp_path / "home/.claude/loadout-friction.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text('{"at": "x", "kind": "refusal", "guard": "merge-guard", "rule": "pr-merge"}\n')
    return log


def test_save_work_flushes_the_friction_log_without_losing_it_or_changing_its_exit(
        clone: Path, tmp_path: Path) -> None:
    log = friction_world(tmp_path, "exit 1")
    (clone / "a.txt").write_text("changed\n")
    done = save(clone, tmp_path, fake_gitleaks(tmp_path, 0))
    assert done.returncode == 0 and "claude/wip/feature-sess1234" in wip_refs(clone)
    assert log.read_text().count("\n") == 1 and not Path(f"{log}.posted").exists()
    assert "friction: not posted" in (tmp_path / "home/.claude/save-work.log").read_text()


def test_save_work_bounds_a_hanging_flush_itself(clone: Path, tmp_path: Path) -> None:
    # The flush's own call timeout is longer than this bound, so only save-work's `timeout` ends it in time.
    friction_world(tmp_path, "exec sleep 60")
    start = time.monotonic()
    done = save(clone, tmp_path, fake_gitleaks(tmp_path, 0), FRICTION_FLUSH_S="2")
    assert done.returncode == 0 and time.monotonic() - start < 8


def test_the_periodic_run_flushes_too(clone: Path, tmp_path: Path) -> None:
    friction_world(tmp_path, "exit 1")
    fake = fake_gitleaks(tmp_path, 0)
    (tmp_path / "bin" / "gitleaks").symlink_to(fake)
    env = {**os.environ, **ID, "HOME": str(tmp_path / "home"), "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin",
           "SAVE_WORK_ROOTS": str(clone.parent), "CLAUDE_CODE_SESSION_ID": "sess1234"}
    done = subprocess.run(["bash", str(HOOKS / "save-work.sh"), "--periodic"], env=env, capture_output=True,
                          text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert done.returncode == 0
    work_log = tmp_path / "home/.claude/save-work.log"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and "friction:" not in (work_log.read_text() if work_log.exists() else ""):
        time.sleep(0.2)
    assert "friction: not posted" in work_log.read_text()


# session-start.sh


@pytest.fixture
def tree(tmp_path: Path) -> dict[str, Path]:
    """A collection clone with stubbed neighbours, a target clone, and a HOME naming it."""
    root = tmp_path / "loadout"
    (root / "cloud/hooks").mkdir(parents=True)
    (root / "cloud/gcp").mkdir()
    shutil.copy(HOOKS / "session-start.sh", root / "cloud/hooks/session-start.sh")
    shutil.copy(HOOKS.parent / "codegraph.sh", root / "cloud/codegraph.sh")
    (root / "cloud/memory.sh").write_text("exit 0\n")
    (root / "cloud/setup.sh").write_text("exit 0\n")
    (root / "cloud/plugins.txt").write_text("")
    (root / "cloud/gcp/status.sh").write_text("echo GCP-STATUS-RAN\n")
    target = tmp_path / "target"
    target.mkdir()
    git(target, "init", "-q")
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude/cloud-target").write_text(str(target) + "\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text("#!/bin/sh\nexit 0\n")  # `docker info` answers: dockerd is left alone
    (bin_dir / "docker").chmod(0o755)
    return {"root": root, "target": target, "home": home, "bin": bin_dir}


def start(tree: dict[str, Path], **env: str) -> str:
    e = {k: v for k, v in os.environ.items() if k not in ("GCP_PROJECT", "CLAUDE_ENV_FILE")}
    e.update({"HOME": str(tree["home"]), "PATH": f"{tree['bin']}:/usr/bin:/bin",
              "CLAUDE_PROJECT_DIR": str(tree["target"]), **env})
    done = subprocess.run(["bash", str(tree["root"] / "cloud/hooks/session-start.sh")], env=e,
                          capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_session_start_runs_the_gcp_status_when_a_project_is_set(tree: dict[str, Path]) -> None:
    assert "GCP-STATUS-RAN" in start(tree, GCP_PROJECT="lab")
    assert "GCP-STATUS-RAN" not in start(tree)


def test_session_start_honours_the_targets_opt_out(tree: dict[str, Path]) -> None:
    (tree["target"] / "docs/agents").mkdir(parents=True)
    (tree["target"] / "docs/agents/no-session-gcp").write_text("this repo uses a project of its own\n")
    out = start(tree, GCP_PROJECT="lab")
    assert "GCP-STATUS-RAN" not in out
    [line] = [x for x in out.splitlines() if "GCP status skipped" in x]
    assert "target declines the session's GCP project" in line
    assert "this repo uses a project of its own" in line
    assert "GCP status skipped" not in start(tree)  # no project, nothing to say


def test_session_start_repeats_an_unresolved_save_work_skip(tree: dict[str, Path]) -> None:
    log = tree["home"] / ".claude/save-work.log"
    log.write_text(
        "2000-01-01T00:00Z /home/user/a (main) -> claude/wip/main-s1 1234abcd\n"
        "2000-01-01T00:01Z SKIPPED /home/user/a (main): gitleaks found a secret in the work to push\n"
        "2000-01-01T00:02Z SKIPPED /home/user/b (dev): gitleaks found a secret in the work to push\n"
        "2000-01-01T00:03Z /home/user/b (dev) -> claude/wip/dev-s1 5678abcd\n"
    )
    [line] = [x for x in start(tree).splitlines() if "save-work did not push" in x]
    assert "SKIPPED /home/user/a (main)" in line
    with log.open("a") as f:
        f.write("2000-01-01T00:04Z /home/user/a (main) -> claude/wip/main-s1 9abcdef0\n")
    assert "save-work did not push" not in start(tree)


def test_session_start_repeats_every_clones_skip_and_unscanned_pushes(tree: dict[str, Path]) -> None:
    log = tree["home"] / ".claude/save-work.log"
    log.write_text(
        "2000-01-01T00:01Z SKIPPED /home/user/my repo (main): gitleaks found a secret in the work to push\n"
        "2000-01-01T00:02Z SKIPPED /home/user/b (dev): the gitleaks scan failed, so nothing went\n"
        "2000-01-01T00:03Z UNSCANNED /home/user/c (x/y): gitleaks is not installed, so this push was NOT scanned\n"
        "2000-01-01T00:03Z /home/user/c (x/y) -> claude/wip/x-y-s1 1234abcd\n"
        "2000-01-01T00:04Z UNSCANNED /home/user/d (main): gitleaks is not installed, so this push was NOT scanned\n"
        "2000-01-01T00:04Z /home/user/d (main) -> claude/wip/main-s1 1234abcd\n"
        "2000-01-01T00:05Z /home/user/d (main) -> claude/wip/main-s1 5678abcd\n"
    )
    said = [x for x in start(tree).splitlines() if x.startswith("cloud: save-work")]
    assert len(said) == 3, said
    assert any("did not push" in x and "/home/user/my repo (main)" in x for x in said)
    assert any("did not push" in x and "/home/user/b (dev)" in x for x in said)
    assert any("NOT scanned" in x and "/home/user/c (x/y)" in x for x in said)
    assert not any("/home/user/d" in x for x in said)  # its latest push was scanned


def test_session_start_lists_the_targets_waiting_labels(tree: dict[str, Path]) -> None:
    script = tree["root"] / "cloud/skills/autopilot/scripts/stale_waits.sh"
    script.parent.mkdir(parents=True)
    script.write_text('[ "$PWD" = "$EXPECT" ] || exit 7\necho "#1 (needs-owner) last changed 2026-01-11"\n')
    out = start(tree, EXPECT=str(tree["target"]))
    assert "cloud: waiting label: #1 (needs-owner) last changed 2026-01-11" in out.splitlines()
    script.write_text('echo "error: could not read repos/o/r/issues" >&2; exit 1\n')
    [line] = [x for x in start(tree).splitlines() if "waiting label" in x]
    assert line.startswith("cloud: waiting labels could not be listed (error: could not read repos/o/r/issues)")
    script.write_text("exit 0\n")
    assert "waiting label" not in start(tree)  # nothing waits, nothing said
    (tree["home"] / ".claude/cloud-target").write_text(str(tree["root"]) + "\n")
    script.write_text("echo SHOULD-NOT-RUN\n")
    assert "SHOULD-NOT-RUN" not in start(tree)  # the collection's own clone is no target of its scripts


def spannercg_stub(tree: dict[str, Path], calls: Path) -> None:
    """A spannercg that logs each run with any backend setting it sees, and keeps an index's state in files."""
    stub = tree["bin"] / "spannercg"
    stub.write_text(
        "#!/bin/sh\n"
        f'[ "$1" = status ] || echo "$1 ${{SPANNERCG_SPANNER_PROJECT:-}}${{SPANNERCG_REGISTRY_REPO_ID:-}}|$XDG_CONFIG_HOME" >> {calls}\n'
        '[ "$1" = status ] && [ -f .spannercg/done ] && n=0 && { [ -f .spannercg/pending ] && n=1; } ; '
        '[ "$1" = status ] && [ -f .spannercg/done ] && r=0 && { [ -f .spannercg/refs ] && r=1; } ; '
        '[ "$1" = status ] && [ -f .spannercg/done ] && echo "{\\"pendingChanges\\":{\\"added\\":0,\\"modified\\":$n,'
        '\\"removed\\":0},\\"index\\":{\\"state\\":\\"complete\\",\\"pendingRefs\\":$r}}"\n'
        '[ "$1" = sync ] && [ ! -d .spannercg ] && exit 1\n'
        '[ "$1" = index ] && mkdir -p .spannercg && touch .spannercg/done && rm -f .spannercg/pending .spannercg/refs\n'
        '[ "$1" = prompt-hook ] && cat\n'
        "exit 0\n"
    )
    stub.chmod(0o755)


def test_session_start_indexes_only_the_clones_that_opt_in_to_the_code_graph(tree: dict[str, Path]) -> None:
    calls, target = tree["home"] / "spannercg.calls", tree["target"]
    spannercg_stub(tree, calls)
    (target.parent / "other").mkdir()
    git(target.parent / "other", "init", "-q")  # a clone without a spannercg.json
    assert "code graph" not in start(tree)
    assert not calls.exists()
    (target / "spannercg.json").write_text("{}\n")
    exclude = target / ".git/info/exclude"
    exclude.write_text("*.log")  # no trailing newline
    backend = {"SPANNERCG_SPANNER_PROJECT": "p", "SPANNERCG_REGISTRY_REPO_ID": "r", "XDG_CONFIG_HOME": str(tree["home"])}
    out = start(tree, **backend)
    assert "cloud: code graph indexed: target." in out
    assert calls.read_text().splitlines() == ["sync |/nonexistent", "index |/nonexistent"]  # no backend reaches it
    assert exclude.read_text().splitlines() == ["*.log", ".spannercg/"]
    assert git(target, "status", "--porcelain") == "?? spannercg.json"  # the index stays out of git status
    rounds = [("fresh", ["sync"]), ("done", ["sync", "index"]), ("pending", ["sync", "index"]), ("refs", ["sync", "index"])]
    for cut, expected in rounds:  # a fresh index syncs; one cut mid-index or mid-sync is rebuilt
        if cut == "done":
            (target / ".spannercg/done").unlink()
        if cut in ("pending", "refs"):
            (target / ".spannercg" / cut).touch()
        calls.unlink()
        assert "cloud: code graph indexed: target." in start(tree)
        assert [c.split()[0] for c in calls.read_text().splitlines()] == expected
    assert exclude.read_text().splitlines().count(".spannercg/") == 1
    calls.unlink()
    out = start(tree, CLAUDE_PROJECT_DIR=str(target.parent / "other"))  # a session in a clone that does not opt in
    assert "code graph" not in out
    assert [c.split()[0] for c in calls.read_text().splitlines()] == ["sync"]


def prompt_hook(tree: dict[str, Path], payload: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HOME": str(tree["home"]), "PATH": f"{tree['bin']}:/usr/bin:/bin"}
    return subprocess.run(["bash", str(tree["root"] / "cloud/codegraph.sh"), "prompt-hook"], input=payload, env=env,
                          capture_output=True, text=True, timeout=30)


def test_the_prompt_hook_answers_only_for_the_opted_in_clone_and_never_fails(tree: dict[str, Path]) -> None:
    target = tree["target"]
    assert prompt_hook(tree, "{}").returncode == 0  # no spannercg: nothing runs
    spannercg_stub(tree, tree["home"] / "spannercg.calls")
    assert prompt_hook(tree, json.dumps({"prompt": "p", "cwd": str(tree["home"])})).stdout == ""  # no clone opts in
    (target / "spannercg.json").write_text("{}\n")
    (target / "sub").mkdir()
    other = target.parent / "other"
    (other / ".spannercg").mkdir(parents=True)  # an index left in a clone that does not opt in
    git(other, "init", "-q")

    def ask(cwd: Path) -> str:
        return prompt_hook(tree, json.dumps({"prompt": "p", "cwd": str(cwd)})).stdout

    assert json.loads(ask(tree["home"])) == {"prompt": "p", "cwd": str(target)}  # outside every clone
    assert json.loads(ask(target / "sub"))["cwd"] == str(target / "sub")
    assert ask(other) == ""
    assert ask(other / ".spannercg") == ""
    broken = prompt_hook(tree, "not json")
    assert (broken.returncode, broken.stdout, broken.stderr) == (0, "", "")


def test_save_work_without_gitleaks_pushes_and_logs_it_unscanned(clone: Path, tmp_path: Path) -> None:
    (clone / "a.txt").write_text("changed\n")
    save(clone, tmp_path, None)
    assert "claude/wip/feature-sess1234" in wip_refs(clone)
    log = (tmp_path / "home/.claude/save-work.log").read_text()
    assert f"UNSCANNED {clone} (feature): gitleaks is not installed" in log
