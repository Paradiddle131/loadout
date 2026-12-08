#!/usr/bin/env python3
"""PreToolUse hook: a PR merges only through the review path, and a commit keeps its hooks.

A reminder for an agent that forgets the path, not a wall against a dishonest one.
- `merge_pull_request` (any MCP server) goes only when the PR's newest trusted gates and review records
  (skills/review/scripts/record.py) are unedited successes on its head, the review is at the paths' tier and depth
  floor or quotes the reason a depth was set, and the merge names that head. `owner-merges` and auto-merge refuse.
- A Bash command whose text mentions a merge or a hook bypass refuses; the text is read, never the shell.
- `merge-guard.py --check <owner>/<repo>#<n>` runs the record checks for scripts (autopilot's merge.sh).
A merge it cannot check fails closed; a guard bug on a Bash command lets it pass.
"""

from __future__ import annotations

import json
import os
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN_PY = ROOT / "skills/review/scripts/plan.py"
MERGE_SH = ROOT / "cloud/skills/autopilot/scripts/merge.sh"
FRICTION = ROOT / "bin/friction"
CLONES = Path("/home/user")  # a cloud session's clones, one per repo
TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
MARKER = re.compile(r"<!-- loadout:(gates|review)((?: [a-z]+=[^\s=]+)+) -->")
TITLE = {"gates": re.compile(r"🤖 Gates: (success|failure)"),
         "review": re.compile(r"🤖 Review: (pass|fail) \((routine|standard|sensitive) tier\)")}
RANK = {"routine": 0, "standard": 1, "sensitive": 2}
DEPTH = {"none": 0, "light": 1, "focused": 2, "full": 3}
PRODUCER = {"gates": "skills/review/scripts/gate_stamp.sh", "review": "skills/review/scripts/verdict.sh"}
DEADLINE = [0.0]  # 30 s per decision, under the hook's 45 s timeout (a timed-out hook does not block)
MENTIONS = [
    ("pr-merge", re.compile(r"\bpr\s+merge\b", re.I)),
    ("merge-endpoint", re.compile(r"pulls/[^/\s]+/merge", re.I)),
    ("merge-mutation", re.compile(r"mergePullRequest|enablePullRequestAutoMerge", re.I)),
    ("no-verify", re.compile(r"--no-verify", re.I)),
    ("hooks-path", re.compile(r"hooksPath\s*=", re.I)),
]


class Unreadable(Exception):
    pass


def call(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    budget = min(10.0, DEADLINE[0] - time.monotonic())
    if budget < 1:
        raise Unreadable("its 30 s budget ran out")
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=budget, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unreadable(f"`{' '.join(args[:3])}` did not finish ({exc})") from exc


def gh(endpoint: str) -> object:
    done = call(["gh", "api", endpoint])
    if done.returncode:
        raise Unreadable(f"`gh api {endpoint}` failed: {(done.stderr or done.stdout).strip()[-200:]}")
    try:
        return json.loads(done.stdout)
    except ValueError as exc:
        raise Unreadable(f"`gh api {endpoint}` answered no JSON") from exc


def origin_repo(cwd: str) -> str | None:
    done = call(["git", "-C", cwd, "remote", "get-url", "origin"])
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/*$", done.stdout.strip())
    return m.group(1) if m else None


def records(repo: str, pr: str) -> dict[str, dict]:
    """The newest trusted comment of each record kind, paged by hand: some proxies refuse `--paginate`."""
    found: list[dict] = []
    for page in range(1, 31):
        got = gh(f"repos/{repo}/issues/{pr}/comments?per_page=100&page={page}")
        if not isinstance(got, list):
            raise Unreadable("the PR's comments came back in an unknown shape")
        found += got
        if len(got) < 100:
            break
    newest: dict[str, dict] = {}
    for c in sorted(found, key=lambda c: (str(c.get("created_at")), c.get("id") or 0)):
        lines = (c.get("body") or "").split("\n")
        m = re.match(r"\s*<!-- loadout:(gates|review)\b", lines[1]) if len(lines) > 1 else None
        if m and c.get("author_association") in TRUSTED:
            newest[m.group(1)] = c
    return newest


def problem(kind: str, c: dict | None, head: str) -> tuple[str, dict]:
    """(why record `c` is no success on `head`, '' when it is; its marker fields)."""
    if c is None:
        return f"no {kind} record: post one with {PRODUCER[kind]}", {}
    where = f"the newest {kind} record ({c.get('html_url')})"
    lines = (c.get("body") or "").split("\n")
    m = MARKER.fullmatch(lines[1].strip())
    title = TITLE[kind].fullmatch(lines[0].strip())
    if c.get("updated_at") != c.get("created_at"):
        return f"{where} was edited after it was posted", {}
    if not m or m.group(1) != kind or not title:
        return f"{where} is malformed", {}
    f = dict(kv.split("=", 1) for kv in m.group(2).split())
    said = {"pass": "success", "fail": "failure"}.get(title.group(1), title.group(1))
    if (f.get("state") != said or kind == "review" and (title.group(2) != f.get("tier") or f.get("depth") not in DEPTH
                                                       or f.get("override", f.get("depth")) != f.get("depth"))):
        return f"{where} is malformed", {}
    if f.get("sha") != head:
        return f"{where} is for {f.get('sha')}, not the head {head}", {"older": True}
    if f["state"] != "success":
        return f"{where} says {f['state']}", {}
    if "override" in f and f"- Depth set to {f['depth']}: \"" not in c.get("body", ""):
        return f"{where} sets depth {f['depth']} without quoting its reason", {}
    return "", f


def rating(repo: str, head: str, base: str, cwd: str) -> tuple[str, str, bool, bool] | None:
    """(tier, floor, pinned, kept) from `plan.py floor` in a clone of `repo` holding the head; pinned when it rated
    against the tip GitHub names, not a local ref; None when no clone can answer."""
    for top in [cwd, *(str(d) for d in sorted(CLONES.glob("*")) if d.name.lower() == repo.split("/")[1].lower())]:
        if (origin_repo(top) or "").lower() != repo.lower():
            continue
        if call(["git", "-C", top, "cat-file", "-e", f"{head}^{{commit}}"]).returncode:
            continue
        tip = (gh(f"repos/{repo}/branches/{base}").get("commit") or {}).get("sha", "")  # type: ignore[union-attr]
        pinned = bool(tip) and call(["git", "-C", top, "cat-file", "-e", f"{tip}^{{commit}}"]).returncode == 0
        ref = tip if pinned else f"origin/{base}"
        if call(["git", "-C", top, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"]).returncode:
            continue
        done = call([sys.executable, str(PLAN_PY), "floor", "--base", ref, "--head", head], cwd=top)
        out = done.stdout.split()
        if done.returncode or len(out) != 4 or out[0] not in RANK or out[1] not in DEPTH:
            raise Unreadable(f"plan.py floor failed on the head: {done.stderr.strip()[-200:]}")
        return out[0], out[1], pinned, out[3] != "none"
    return None


def check_merge(repo: str | None, pr: str | None, expected: str | None, cwd: str, named: bool = True) -> tuple[str,
                                                                                                                str]:
    """(why the merge is refused, '' when it may go; the head checked)."""
    if not repo or not pr:
        return "the merge names no repository or PR", ""
    info = gh(f"repos/{repo}/pulls/{pr}")
    head = ((info.get("head") or {}).get("sha") or "") if isinstance(info, dict) else ""
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise Unreadable(f"PR {pr} shows no head commit")
    if any(str(lb.get("name")).lower() == "owner-merges" for lb in info.get("labels") or []):
        return f"PR {pr} carries `owner-merges`: the merge is the owner's", head
    if expected and expected != head:
        return f"the merge names head {expected}, but PR {pr}'s head is now {head}: check the new head", head
    base = (info.get("base") or {}).get("repo", {}).get("default_branch", "")
    rated = rating(repo, head, base, cwd)
    if rated is None:
        return (f"no local clone of {repo} holds the head {head} and {base}, so its tier cannot be checked: "
                f"`git fetch origin {base} {head}` in one"), head
    tier, floor, pinned, kept = rated
    newest = records(repo, pr)
    problems = []
    why, _ = problem("gates", newest.get("gates"), head)
    problems += [why] if why else []
    why, review = problem("review", newest.get("review"), head)
    if floor == "none" and pinned:
        if why and newest.get("review") and not review.get("older") and "no review record" not in why:
            problems.append(why)
    elif why:
        problems.append(why)
    elif RANK[review["tier"]] < RANK[tier]:
        problems.append(f"the review is {review['tier']} tier, but the head's paths make it {tier}")
    elif DEPTH[review["depth"]] < DEPTH[floor] and "override" not in review:
        problems.append(f"the review is depth {review['depth']}, below the paths' floor {floor}")
    elif review.get("override") == "none" and (kept or not pinned):
        problems.append("the review sets no reviewer, but the paths keep a lens" if kept else
                        f"the review sets no reviewer, but the paths were not rated against {base}'s tip on GitHub")
    if problems:
        return f"PR {pr} at {head}: " + "; ".join(problems), head
    if named and not expected:
        return f"both records pass on {head}: repeat the merge with `expectedHeadSha: {head}`", head
    return "", head


def decide(event: dict) -> tuple[str, str]:
    """(why the call is refused, the rule); ('', '') when it passes."""
    DEADLINE[0] = time.monotonic() + 30
    tool, data = event.get("tool_name") or "", event.get("tool_input") or {}
    if re.fullmatch(r"mcp__.+__enable_pr_auto_merge", tool):
        return "auto-merge merges later, at a head nobody checked: merge once both records pass", "auto-merge"
    if re.fullmatch(r"mcp__.+__merge_pull_request", tool):
        repo = f"{data.get('owner')}/{data.get('repo')}" if data.get("owner") and data.get("repo") else None
        number = str(data.get("pullNumber") or "")
        why = check_merge(repo, number if number.isdigit() else None, data.get("expectedHeadSha") or None,
                          event.get("cwd") or os.getcwd())[0]
        return why, "merge-records" if why else ""
    if tool == "Bash" and isinstance(data.get("command"), str):
        for rule, pattern in MENTIONS:
            if pattern.search(data["command"]):
                return (f"the command's text mentions `{rule}`, and this guard reads text, not shell. To merge, use "
                        f"the MCP merge tool with `expectedHeadSha`, or `{MERGE_SH} <pr>`; a failing hook reports "
                        "something to fix. To only mention the words, write them to a file with the Write tool "
                        "(`git commit -F <file>`, `gh api ... -F body=@<file>`), and search with Grep"), rule
    return "", ""


def note(rule: str) -> None:
    """The guard and the rule in the friction log (bin/friction), never the command."""
    try:
        runpy.run_path(str(FRICTION), run_name="friction")["record_refusal"]("merge-guard", rule)
    except Exception:  # noqa: BLE001 -- the log is a courtesy
        pass


def main() -> int:
    if sys.argv[1:2] == ["--check"]:
        m = re.fullmatch(r"(?:([^/\s#]+/[^/\s#]+)#)?(\d+)", sys.argv[2]) if len(sys.argv) == 3 else None
        if not m:
            print("usage: merge-guard.py --check <owner>/<repo>#<n> | <n>", file=sys.stderr)
            return 2
        DEADLINE[0] = time.monotonic() + 30
        try:
            why, head = check_merge(m.group(1) or origin_repo(os.getcwd()), m.group(2), None, os.getcwd(), False)
        except Exception as exc:  # noqa: BLE001 -- fail closed
            why, head = f"it cannot check the merge, so it fails closed ({exc})", ""
        print(f"merge-guard: refused: {why}." if why else head, file=sys.stderr if why else sys.stdout)
        return 1 if why else 0
    try:
        event = json.loads(sys.stdin.read())
    except (ValueError, RecursionError):
        event = None
    if not isinstance(event, dict):
        return 0
    try:
        why, rule = decide(event)
    except Exception as exc:  # noqa: BLE001 -- a merge fails closed; a Bash command passes
        merge = (event.get("tool_name") or "") != "Bash"
        why, rule = (f"it cannot check the merge, so it fails closed ({exc})", "unreadable") if merge else ("", "")
    if why:
        note(rule)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": f"Merge guard: refused: {why}."}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
