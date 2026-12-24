"""The merge guard (cloud/hooks/merge-guard.py) against a stub `gh` and throwaway clones."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent
GUARD = HOOKS / "merge-guard.py"
STUB = HOOKS.parent.parent / "skills/review/scripts/tests/stub_gh.py"
REPO = "example-owner/example-repo"
ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **ID}).stdout.strip()


class Fx:
    """A clone whose origin is named like the repo, a PR from `work` to `main`, and the stub's files."""

    def __init__(self, tmp: Path, changed: str) -> None:
        self.dir, self.bin, self.repo = tmp / "fx", tmp / "bin", tmp / "clone"
        for p in (self.dir, self.bin):
            p.mkdir()
        STUB.chmod(0o755)
        (self.bin / "gh").symlink_to(STUB)
        remote = tmp / "example-owner" / "example-repo.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        git(self.repo, "remote", "add", "origin", str(remote.resolve()))
        (self.repo / "src").mkdir()
        (self.repo / "src/a.py").write_text("a\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        git(self.repo, "push", "-q", "origin", "main")
        git(self.repo, "fetch", "-q", "origin")
        git(self.repo, "checkout", "-qb", "work")
        (self.repo / changed).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / changed).write_text("changed\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "change")
        self.head = git(self.repo, "rev-parse", "HEAD")
        self.pr(labels=[])
        (self.dir / "branches.json").write_text(json.dumps({"main": git(self.repo, "rev-parse", "main")}))
        self.comments()

    def pr(self, labels: list[str]) -> None:
        (self.dir / "pr.json").write_text(json.dumps({"head": {"sha": self.head}, "labels": [{"name": x} for x in
                                                     labels], "base": {"repo": {"default_branch": "main"}}}))

    def comments(self, *bodies: str, assoc: str = "OWNER", edited: bool = False) -> None:
        (self.dir / "comments.json").write_text(json.dumps([
            {"id": i, "body": b, "author_association": assoc, "created_at": f"2000-01-01T00:{i:02d}:00Z",
             "updated_at": f"2000-01-01T00:{i:02d}:{'01' if edited else '00'}Z", "html_url": f"https://x/{i}"}
            for i, b in enumerate(bodies)]))

    def env(self) -> dict[str, str]:
        return {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_DIR": str(self.dir)}

    def hook(self, event: dict) -> str | None:
        done = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"cwd": str(self.repo), **event}),
                              capture_output=True, text=True, env=self.env())
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if done.stdout else None

    def merge(self, head: str | None = None) -> str | None:
        return self.hook({"tool_name": "mcp__github__merge_pull_request",
                          "tool_input": {"owner": "example-owner", "repo": "example-repo", "pullNumber": 1,
                                         "expectedHeadSha": head or self.head}})


def gates(sha: str, state: str = "success") -> str:
    return f"🤖 Gates: {state}\n<!-- loadout" f":gates sha={sha} state={state} -->\n"


def review(sha: str, tier: str = "standard", depth: str = "light", state: str = "success",
           override: str = "") -> str:
    title = "pass" if state == "success" else "fail"
    extra = f" override={override}" if override else ""
    reason = f'\n- Depth set to {override}: "a reason in words"' if override else ""
    return (f"🤖 Review: {title} ({tier} tier)\n<!-- loadout:review sha={sha} state={state} tier={tier} "
            f"reviewed={sha} depth={depth}{extra} -->{reason}\n")


@pytest.fixture
def fx(tmp_path: Path) -> Fx:
    return Fx(tmp_path, "src/b.py")


def test_settings_hooks_register_the_guard_for_bash_and_the_merge_tools() -> None:
    hooks = json.loads((HOOKS / "settings-hooks.json").read_text())["hooks"]["PreToolUse"]
    [entry] = [m for m in hooks if any("merge-guard.py" in h["command"] for h in m["hooks"])]
    for name in ("Bash", "mcp__github__merge_pull_request", "mcp__github__enable_pr_auto_merge"):
        assert re.search(entry["matcher"], name), name
    assert not re.search(entry["matcher"], "Read")


def test_both_records_on_the_named_head_pass(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head))
    assert fx.merge() is None


@pytest.mark.parametrize("bodies, why", [
    ((), "no gates record"),
    ((gates("0" * 40), review("0" * 40)), "not the head"),
    ((gates("HEAD", "failure"),), "says failure"),
    ((gates("HEAD"), review("HEAD", state="failure")), "says failure"),
    ((gates("HEAD"), review("HEAD", depth="none")), "below the paths' floor"),
    ((gates("HEAD"), review("HEAD", depth="single")), "below the paths' floor"),
    ((gates("HEAD"), review("HEAD", tier="routine", depth="light")), "routine tier"),
    ((gates("HEAD"), "🤖 Review: pass (standard tier)\n<!-- loadout:review sha=HEAD state=success -->\n"),
     "malformed"),
    ((gates("HEAD"), review("HEAD", depth="none").replace("depth=none", "depth=none override=none")),
     "without quoting"),
])
def test_records_that_do_not_pass_refuse(fx: Fx, bodies: tuple[str, ...], why: str) -> None:
    fx.comments(*(b.replace("HEAD", fx.head) for b in bodies))
    assert why in (fx.merge() or ""), fx.merge()


def test_a_behind_pr_is_rated_against_the_default_branchs_tip_on_github(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head))
    git(fx.repo, "checkout", "-q", "main")
    (fx.repo / "REVIEW.md").write_text("## Sensitive\n- `src/**` — now guarded\n")
    git(fx.repo, "add", "-A")
    git(fx.repo, "commit", "-qm", "guard src")
    tip = git(fx.repo, "rev-parse", "HEAD")
    git(fx.repo, "push", "-q", "origin", "main")
    # the clone as it was before another session's merge: neither the ref nor the commit
    git(fx.repo, "checkout", "-q", "work")
    git(fx.repo, "branch", "-qf", "main", f"{tip}^")
    git(fx.repo, "update-ref", "refs/remotes/origin/main", "main")
    git(fx.repo, "reflog", "expire", "--expire=now", "--all")
    git(fx.repo, "gc", "-q", "--prune=now")
    (fx.dir / "branches.json").write_text(json.dumps({"main": tip}))
    assert "make it sensitive" in (fx.merge() or ""), fx.merge()
    (fx.dir / "branches.json").write_text(json.dumps({"main": "b" * 40}))
    assert "no local clone" in (fx.merge() or ""), "a tip nobody can fetch refuses"


def test_only_trusted_unedited_records_count(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head), assoc="CONTRIBUTOR")
    assert "no gates record" in (fx.merge() or "")
    fx.comments(gates(fx.head), review(fx.head), edited=True)
    assert "edited" in (fx.merge() or "")


def test_a_depth_set_with_its_reason_counts(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head, depth="none", override="none"))
    assert fx.merge() is None
    fx.comments(gates(fx.head), review(fx.head, depth="single", override="single"))
    assert fx.merge() is None


def test_a_set_none_refuses_where_the_paths_keep_a_lens(tmp_path: Path) -> None:
    fx = Fx(tmp_path, "AGENTS.md")
    fx.comments(gates(fx.head), review(fx.head, tier="sensitive", depth="none", override="none"))
    assert "keep a lens" in (fx.merge() or "")
    fx.comments(gates(fx.head), review(fx.head, tier="sensitive", depth="focused"))
    assert fx.merge() is None


def test_a_routine_change_needs_only_the_gates_record(tmp_path: Path) -> None:
    fx = Fx(tmp_path, "notes.md")
    fx.comments(gates(fx.head))
    assert fx.merge() is None
    fx.comments(gates(fx.head), review(fx.head, tier="routine", depth="none", state="failure"))
    assert "says failure" in (fx.merge() or "")


def test_a_merge_must_name_the_current_head(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head))
    assert "is now" in (fx.merge("1" * 40) or "")
    reason = fx.hook({"tool_name": "mcp__github__merge_pull_request",
                      "tool_input": {"owner": "example-owner", "repo": "example-repo", "pullNumber": 1}})
    assert "expectedHeadSha" in (reason or "")


def test_owner_merges_and_auto_merge_refuse(fx: Fx) -> None:
    fx.comments(gates(fx.head), review(fx.head))
    fx.pr(labels=["Owner-Merges"])
    assert "owner-merges" in (fx.merge() or "")
    assert fx.hook({"tool_name": "mcp__github__enable_pr_auto_merge", "tool_input": {}})


def test_no_clone_holding_the_head_refuses(fx: Fx) -> None:
    fx.head = "2" * 40
    fx.pr(labels=[])
    fx.comments(gates(fx.head), review(fx.head))
    assert "no local clone" in (fx.merge() or "")


def test_unreadable_github_fails_closed(fx: Fx) -> None:
    os.environ["STUB_FAIL"] = "comments"
    try:
        assert "fails closed" in (fx.merge() or "")
    finally:
        del os.environ["STUB_FAIL"]


@pytest.mark.parametrize("command", [
    "gh pr merge 12 --squash", "GH PR\tMERGE 12", f"gh api -X PUT repos/{REPO}/pulls/12/merge",
    "gh api graphql -f query='mutation{mergePullRequest(input:{}){x}}'", "git commit --no-verify -m x",
    "git -c core.hooksPath=/dev/null commit -m x", "bash $AP/scripts/merge.sh 5; gh pr merge 6",
])
def test_a_command_mentioning_a_merge_or_hook_bypass_refuses(fx: Fx, command: str) -> None:
    assert "Write tool" in (fx.hook({"tool_name": "Bash", "tool_input": {"command": command}}) or "")


@pytest.mark.parametrize("command", [
    "git merge main", "gh pr view 12", f"gh api repos/{REPO}/pulls/5", "git config core.hooksPath .githooks",
    "bash $AP/scripts/merge.sh 12", 'echo "the pr merged"',
])
def test_ordinary_commands_pass(fx: Fx, command: str) -> None:
    assert fx.hook({"tool_name": "Bash", "tool_input": {"command": command}}) is None


def test_check_mode_prints_the_head_or_the_reason(fx: Fx) -> None:
    def check() -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(GUARD), "--check", f"{REPO}#1"], cwd=fx.repo,
                              capture_output=True, text=True, env=fx.env())
    fx.comments(gates(fx.head), review(fx.head))
    assert check().stdout.strip() == fx.head
    fx.comments(gates(fx.head))
    done = check()
    assert done.returncode == 1 and "no review record" in done.stderr
