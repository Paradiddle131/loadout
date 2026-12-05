#!/usr/bin/env python3
"""PreToolUse hook: a PR merges through the review path, and a commit keeps its hooks.

A reminder for an agent that forgets the review path, not a wall against a determined or dishonest one: by
design it reads two things and stops nothing else.

The merge tool: any MCP server's `merge_pull_request` may merge a PR only when its newest gates record
(skills/review/scripts/gate_stamp.sh) and newest review record (skills/review/scripts/verdict.sh), PR comments
by the owner, a member or a collaborator whose first line is `🤖 Gates: <state>` or `🤖 Review: <result>
(<tier> tier)` and second the marker `<!-- loadout:<gates|review> sha=<head> state=success|failure [tier=..]
[reviewed=..] [depth=..] [override=..] -->`, are unedited, well formed, agree with their first line and name the
PR's current head as a success. In a local clone holding the head and the default branch GitHub names, the review skill's
`plan.py floor` (tier.sh's tier and the paths' depth floor) runs against that branch's tip as GitHub's branches API
names it when the clone holds that commit, else against `origin/<that branch>`; a review below the paths' tier
refuses, as does a record whose `depth` is below the floor unless its `override` names that depth (a set depth,
which verdict.sh records with the lead's reason or the owner's words, and which counts only on a record that quotes
one of them, or on a repost whose link leads, through trusted and unedited review records of the PR, to one that
does), and so does a check that fails or runs out of time. The clone is the session's working directory, else the
cloud's `/home/user/<repo name>`; with neither holding the head and a copy of the default branch the floor cannot be
computed, and the merge is refused. A review record without `depth` never counts.
A record whose override is `none` (no reviewer ran, verdict.sh --depth none) counts like any set depth when it quotes
the owner's words; quoting only the lead's reason, it is refused when `plan.py floor` says the paths keep a lens
(`kept` other than `none`), when a record of the PR carries a raise, or when the paths were not rated against
GitHub's tip.
When the floor is `none` and it was computed against GitHub's tip, no review record is needed: the gates record
alone lets the merge go when the newest trusted review record is absent, for an older head, or an unedited,
well-formed success; an edited, malformed, depth-less or failing one holds the merge.
A raise (the review skill's `--raise`) holds the change to a review at `light` at least: when the round line (third
line) of any gates or review marker comment of the PR by the owner, a member or a collaborator carries a `raise=` pair,
whatever that record's head, shape or edits, the floor `none` gives no relief, and the newest review record must name
the head at depth `light` or above, as on any other path, or set `none` by the owner's words. The guard reads that pair and no other part of the round
line; a raise that was never recorded (passed to plan.py alone) is not on the PR, and the guard cannot see it.
The merge must name the head checked (`expectedHeadSha`), so GitHub refuses it if a push lands in between. A PR
labelled `owner-merges`, in any case, is refused whatever its records (the merge is the owner's), here and in `--check`. `enable_pr_auto_merge` is refused.

Bash: the command is read as text, never as shell. A command whose text holds one of the five MENTIONS
patterns (`pr merge`, `pulls/<n>/merge`, a GraphQL merge mutation, `--no-verify`, `hooksPath=`) is refused,
wherever the words sit, a quoted message or a search included; the refusal says how to
merge (the MCP merge tool, or the autopilot's merge.sh, which runs `--check` below itself) and how to search or
write such words without them in a command. Anything else passes, with no network call.
Not read, by design: a merge spelled so the words do not appear (a variable, an encoded path, another client),
`git commit -n`, `git config core.hooksPath`, a script or program that merges, the web UI. Hooks never see the
commands a hook or script runs (save-work's push, merge.sh's merge).

Each refusal in hook mode is noted in the friction log (bin/friction): the guard's name and the rule, never the
command. Bounds: one 30 s budget per merge-tool decision, under the hook's 45 s timeout (a timed-out hook does
not block); a merge it cannot check (GitHub unreadable, a guard failure, input it cannot parse) is
refused; a guard failure on a Bash command passes it.

Hook mode (no arguments): the hook's JSON on stdin, a deny decision or nothing on stdout, exit 0. Check
mode, for scripts: `merge-guard.py --check <owner>/<repo>#<n>` (or `<n>`, the repo from the origin) runs the
record checks and prints the head it checked (exit 0) or the reason on stderr (exit 1; 2 for usage).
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
PRODUCER = {
    "gates": "skills/review/scripts/gate_stamp.sh -- <the repo's gate command>",
    "review": "skills/review/scripts/verdict.sh <pr> --tier ... --result pass --reviewed <head> ...",
}
TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
OWNER_MERGES = "owner-merges"  # a PR label: the merge is the owner's alone
MARKER = re.compile(r"<!-- loadout:(gates|review)((?: [a-z]+=[^\s=]+)+) -->")
TITLE = {"gates": re.compile(r"🤖 Gates: (success|failure)"),
         "review": re.compile(r"🤖 Review: (pass|fail) \((routine|standard|sensitive) tier\)")}
FIELDS = {"gates": {"sha", "state"}, "review": {"sha", "state", "tier", "reviewed", "depth", "override"}}
OVERRIDES = ("none", "light", "focused", "full")  # what verdict.sh's --reason or --owner may set a round's depth to
# The lines verdict.sh writes under the marker of a round whose depth was set: the lead's reason or the owner's words,
# or a repost's link to the record it carries, which the guard follows to a record that quotes one of them.
QUOTED = {"owner": re.compile(r'- Owner override: depth (none|light|focused|full), by the owner\'s words: ".*\S.*"'),
          "lead": re.compile(r'- Lead depth: depth (none|light|focused|full), by the lead\'s reason: ".*\S.*"')}
CARRIED = [re.compile(r"- Owner override: depth (light|focused|full), carried from the reposted round's record "
                      r"\((https://\S+)\), which quotes the owner"),
           re.compile(r"- Lead depth: depth (light|focused|full), carried from the reposted round's record "
                      r"\((https://\S+)\), which gives the lead's reason")]
# A record's raise: a `raise=` pair on its third line when that line opens a round line (plan.py's RAISE_PAIR).
ROUND_OPEN = re.compile("[ \t]*<!-- loadout" r":round\b")
RAISE_PAIR = re.compile(r"(?:^|\s)raise=([A-Za-z0-9._,:-]+)(?=\s|$)")
CLONES = Path("/home/user")  # where a cloud session's clones live, one per repo, by its name
RANK = {"routine": 0, "standard": 1, "sensitive": 2}
DEPTH = {"none": 0, "light": 1, "focused": 2, "full": 3}
PLAN_PY = ROOT / "skills/review/scripts/plan.py"
MERGE_SH = ROOT / "cloud/skills/autopilot/scripts/merge.sh"
FRICTION = ROOT / "bin/friction"
MAX_PAGES = 30
TIMEOUT = 10  # any one call
try:  # tests shrink it; nothing raises it
    BUDGET = min(30.0, float(os.environ.get("MERGE_GUARD_BUDGET_S") or 30))
except ValueError:
    BUDGET = 30.0
_deadline = [time.monotonic() + BUDGET]

# (rule id, what the text mentions, pattern, kind). Each pattern is literals, one character class repeated and
# word boundaries, so a search is linear in the command's length.
MENTIONS = [
    ("pr-merge", "`pr merge`", re.compile(r"\bpr\s+merge\b", re.IGNORECASE), "merge"),
    ("merge-endpoint", "a `pulls/<n>/merge` endpoint", re.compile(r"pulls/[^/\s]+/merge", re.IGNORECASE), "merge"),
    ("merge-mutation", "a GraphQL merge mutation",
     re.compile(r"mergePullRequest|enablePullRequestAutoMerge", re.IGNORECASE), "merge"),
    ("no-verify", "`--no-verify`", re.compile(r"--no-verify", re.IGNORECASE), "hooks"),
    ("hooks-path", "a `hooksPath=` override", re.compile(r"hooksPath\s*=", re.IGNORECASE), "hooks"),
]
ADVICE = {
    "merge": ("To merge, use the MCP merge tool (`merge_pull_request` with `expectedHeadSha`), which this guard "
              "checks against the PR's gates and review records, or run `{merge_sh} <pr>` from the repo's root."),
    "hooks": ("A hook that fails is reporting something: fix what it names, or ask the owner about a deliberate "
              "exception, instead of bypassing it."),
}
MENTION_ONLY = ("If the command only mentions these words: search with the Grep tool, write the text with the "
                "Write tool, put a commit message in a file and run `git commit -F <file>`, and send a body as "
                "`gh api ... -F body=@<file>`.")
FRICTION_LINE = ("If this refusal got in your way, note it before working around it: write what you were doing "
                 "and what you did instead to a file with the Write tool, in generic words (no repo name, path, "
                 "data or secret: it is posted on this collection's tracker, which may be public), then run "
                 "`{friction} note --file <file> --part merge-guard`")
AUTO_MERGE = ("auto-merge merges later, at a head nobody checked; merge by hand once both records are "
              "on the PR's head")


class Unreadable(Exception):
    """GitHub could not be read: the merge is refused (fail closed)."""


def left() -> float:
    """Seconds left of this decision's budget, for the next call's timeout."""
    return min(TIMEOUT, _deadline[0] - time.monotonic())


def gh_json(endpoint: str) -> object:
    budget = left()
    if budget < 1:
        raise Unreadable(f"its {BUDGET:.0f} s budget for reading GitHub ran out before `gh api {endpoint}`")
    try:
        done = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True,
                              timeout=budget, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unreadable(f"`gh api {endpoint}` did not run ({exc})") from exc
    if done.returncode != 0:
        why = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no output"]
        raise Unreadable(f"`gh api {endpoint}` failed: {why[0]}")
    try:
        return json.loads(done.stdout)
    except ValueError as exc:
        raise Unreadable(f"`gh api {endpoint}` answered something that is not JSON") from exc


def git_out(*args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, timeout=max(0.1, left()),
                              check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def origin_repo(cwd: str) -> str | None:
    done = git_out("-C", cwd, "remote", "get-url", "origin")
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/*$", done.stdout.strip()) if done else None
    return f"{m.group(1)}/{m.group(2)}" if m else None


def comments(repo: str, number: str) -> list[dict]:
    """Every comment on the PR, paged by hand (`--paginate` follows links some proxies refuse)."""
    out: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        got = gh_json(f"repos/{repo}/issues/{number}/comments?per_page=100&page={page}")
        if not isinstance(got, list):
            raise Unreadable(f"the comments of PR {number} came back in an unknown shape")
        out += [c for c in got if isinstance(c, dict)]
        if len(got) < 100:
            return out
    raise Unreadable(f"PR {number} has more than {MAX_PAGES * 100} comments")


def body_lines(c: dict) -> list[str]:
    return (c.get("body") or "").replace("\r\n", "\n").split("\n")


def depth_quoted(override: str, c: dict, trusted: list[dict]) -> set[str]:
    """What review record `c` quotes as having set its depth `override` (`owner`, `lead`, both, or nothing): its own
    `by the lead's reason` or `by the owner's words` line, or, on a repost's `carried from` line whose link names
    another trusted, unedited review record of this PR with the same override, what that record quotes (followed to
    the end of the chain; a loop, a dead link or a record without a quote adds nothing).

    Each linked record is read once, whatever links lead to it, so the walk is linear in the PR's comments."""
    by_url = {o.get("html_url"): o for o in trusted}
    todo, seen, found = [c], set(), set()
    while todo:
        for ln in body_lines(todo.pop())[3:]:
            s = ln.strip()
            found |= {k for k, rx in QUOTED.items() if (m := rx.fullmatch(s)) and m.group(1) == override}
            m = next((m for rx in CARRIED if (m := rx.fullmatch(s))), None)
            if m and m.group(1) == override and m.group(2) not in seen:
                seen.add(m.group(2))
                o = by_url.get(m.group(2))
                lines = body_lines(o) if o else []
                marker = MARKER.fullmatch(lines[1].strip()) if len(lines) > 1 else None
                if (o and o.get("updated_at") == o.get("created_at") and marker and marker.group(1) == "review"
                        and f" override={override} " in f" {marker.group(2)} "):
                    todo.append(o)
    return found


def recorded_raises(trusted: list[dict]) -> list[str]:
    """The raise reasons the round lines of the PR's trusted marker comments carry, whatever their head, shape or
    edits: a raise only asks for more review, so a record that counts for nothing else still holds its raise."""
    found: set[str] = set()
    for c in trusted:
        lines = body_lines(c)
        if len(lines) > 2 and ROUND_OPEN.match(lines[2]):
            for m in RAISE_PAIR.finditer(lines[2]):
                found |= {r for r in m.group(1).split(",") if r}
    return sorted(found)


def record_problem(kind: str, c: dict, head: str, trusted: list[dict] | None = None) -> tuple[str, dict]:
    """Why `c`, the newest trusted marker comment of `kind`, records no success on `head` ('' when it does); `trusted`
    is the PR's trusted comments, where a repost's override is traced to the record that quotes its basis."""
    lines = body_lines(c)
    where = f"the newest {kind} record ({c.get('html_url') or 'comment ' + str(c.get('id'))})"
    if c.get("updated_at") != c.get("created_at"):
        return f"{where} was edited after it was posted, so it does not count", {}
    m = MARKER.fullmatch(lines[1].strip()) if len(lines) > 1 else None
    title = TITLE[kind].fullmatch(lines[0].strip())
    if not m or m.group(1) != kind or not title:
        return f"{where} has a malformed first line or marker", {}
    pairs = [kv.split("=", 1) for kv in m.group(2).split()]
    fields = dict(pairs)
    shas = [fields.get("sha", "")] + ([fields["reviewed"]] if "reviewed" in fields else [])
    if (len(fields) != len(pairs) or not {"sha", "state"} <= set(fields) <= FIELDS[kind]
            or not all(re.fullmatch(r"[0-9a-f]{40}", s) for s in shas)
            or (kind == "review" and fields.get("tier") not in RANK)
            or ("depth" in fields and fields["depth"] not in DEPTH)
            or ("override" in fields and (fields["override"] not in OVERRIDES
                                          or fields["override"] != fields.get("depth")))):
        return f"{where} has a malformed marker", {}
    state = fields["state"]
    said = title.group(1) if kind == "gates" else {"pass": "success", "fail": "failure"}[title.group(1)]
    if state not in ("success", "failure") or said != state or (
            kind == "review" and title.group(2) != fields.get("tier")):
        return f"{where} has a marker that disagrees with its first line", {}
    if fields["sha"] != head:
        return (f"{where} is for {fields['sha']}, not the head {head}: a record for an older head does not "
                "count"), {"older": True}
    if kind == "review" and "depth" not in fields:
        return f"{where} carries no depth, so its depth floor cannot be checked", {}
    bases = depth_quoted(fields["override"], c, trusted or []) if kind == "review" and "override" in fields else set()
    if kind == "review" and "override" in fields and not bases:
        return (f"{where} carries override={fields['override']} but no `- Lead depth:` line giving the lead's reason "
                "nor `- Owner override:` line quoting the owner's words, or one carried from a record of this PR that "
                "does, so the override does not count"), {}
    fields["bases"] = bases
    if state != "success":
        return f"{where} says {state}", {"state": state}
    return "", fields


def clones_by_name(name: str) -> list[Path]:
    """The folders under CLONES named `name` in any letter case, the exact spelling first: where a cloud session keeps
    the repo's clone; paths_rating still checks each one's origin."""
    try:
        found = [d for d in CLONES.iterdir() if d.name.lower() == name.lower() and d.is_dir()]
    except OSError:
        return []
    return sorted(found, key=lambda d: (d.name != name, d.name))


def paths_rating(repo: str, head: str, base: object, cwd: str) -> tuple[str, str, bool, bool] | None:
    """(tier, depth floor, pinned, kept) of the head's paths, from `plan.py floor` in a local clone of `repo`: `kept`
    is whether a set depth keeps a lens on them (its second line, `kept <lenses>` or `kept none`).

    The base is the default branch's tip as GitHub's branches API names it when the clone holds that commit (pinned),
    else `origin/<base>` in the clone (not pinned: a local ref the session can move). None when no local clone holds
    both the head and a base (the check cannot run, and check_merge refuses the merge). Once one does, the check must finish: plan.py
    failing, or running out of time, refuses as unreadable.
    """
    top_done = git_out("-C", cwd, "rev-parse", "--show-toplevel")
    top = top_done.stdout.strip() if top_done else ""
    if not top or (origin_repo(top) or "").lower() != repo.lower() or not PLAN_PY.is_file():  # GitHub ignores case
        return None
    held = git_out("-C", top, "cat-file", "-e", f"{head}^{{commit}}")
    if held is None:
        raise Unreadable("it ran out of time looking for the head in the local clone, so it cannot rule out a "
                         "review below the head's tier")
    if held.returncode:
        return None
    if not isinstance(base, str) or not base:
        raise Unreadable("GitHub named no default branch for the repo, so tier.sh has no base to compare with")
    ref, pinned = None, False
    try:
        tip = ((gh_json(f"repos/{repo}/branches/{base}") or {}).get("commit") or {}).get("sha")
    except (Unreadable, AttributeError):
        tip = None
    if isinstance(tip, str) and re.fullmatch(r"[0-9a-f]{40}", tip):
        got = git_out("-C", top, "cat-file", "-e", f"{tip}^{{commit}}")
        if got is not None and got.returncode == 0:
            ref, pinned = tip, True
    if ref is None:
        local = git_out("-C", top, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{base}^{{commit}}")
        if not local or local.returncode:
            return None  # this clone has no copy of the default branch: it cannot answer
        ref = f"origin/{base}"
    budget = left()
    if budget < 1:
        raise Unreadable("no time was left to run tier.sh on the head, which this clone holds")
    try:
        done = subprocess.run([sys.executable, str(PLAN_PY), "floor", "--base", ref, "--head", head], cwd=top,
                              capture_output=True, text=True, timeout=budget, check=False)
    except subprocess.TimeoutExpired as exc:
        raise Unreadable(f"tier.sh (plan.py floor) did not finish on the head within {budget:.0f} s") from exc
    except OSError as exc:
        raise Unreadable(f"tier.sh (plan.py floor) did not run ({exc})") from exc
    lines = done.stdout.split("\n")
    out, kept = lines[0].split(), (lines[1] if len(lines) > 1 else "").split()
    # The kept lenses are names tiers.py's LENS_LIST reads from REVIEW.md: word characters and hyphens.
    if (done.returncode != 0 or len(out) != 2 or out[0] not in RANK or out[1] not in DEPTH or len(kept) != 2
            or kept[0] != "kept" or not re.fullmatch(r"none|[\w-]+(?:,[\w-]+)*", kept[1])):
        why = (done.stderr.strip().splitlines() or ["no output"])[-1]
        raise Unreadable(f"tier.sh failed on the head (plan.py floor): {why}")
    return out[0], out[1], pinned, kept[1] != "none"


def check_merge(repo: str | None, number: str | None, expected: str | None, cwd: str = ".",
                require_named: bool = True) -> tuple[str, str]:
    """(deny reason, head checked) for merging PR `number` of `repo`; no reason: allowed."""
    if not repo:
        return "refused a PR merge that names no repository: pass its owner and name", ""
    if not number:
        return "refused a PR merge that names no PR: pass the PR number", ""
    pr = gh_json(f"repos/{repo}/pulls/{number}")
    pr = pr if isinstance(pr, dict) else {}
    head = (pr.get("head") or {}).get("sha")
    if not head or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise Unreadable(f"PR {number} in {repo} shows no head commit")
    if any(isinstance(lb, dict) and str(lb.get("name")).lower() == OWNER_MERGES for lb in pr.get("labels") or []):
        return (f"refused merging PR {number} of {repo}: it carries `{OWNER_MERGES}`, so the merge is the "
                "owner's: they merge it in GitHub, or remove the label themselves"), head
    if expected and expected != head:
        return (f"refused merging PR {number} of {repo}: the merge names head {expected}, but the PR's head "
                f"is now {head}. Check the new head's gates and review, then merge naming it"), head
    newest: dict[str, dict] = {}
    trusted: list[dict] = []  # every trusted marker comment, where a repost's override is traced to its quote
    ignored: dict[str, set[str]] = {"gates": set(), "review": set()}
    for c in sorted(comments(repo, number), key=lambda c: (str(c.get("created_at")), c.get("id") or 0)):
        lines = body_lines(c)
        m = re.match(r"\s*<!-- loadout:(gates|review)\b", lines[1]) if len(lines) > 1 else None
        if not m:
            continue
        if c.get("author_association") in TRUSTED:
            newest[m.group(1)] = c
            trusted.append(c)
        else:
            ignored[m.group(1)].add(str(c.get("author_association")))
    base = ((pr.get("base") or {}).get("repo") or {}).get("default_branch")
    rated = paths_rating(repo, head, base, cwd)
    cloud_clone = CLONES / repo.split("/")[-1]
    for named in clones_by_name(repo.split("/")[-1]):  # GitHub ignores case, so a merge may name it in any
        if rated is not None:
            break
        if named.resolve() != Path(cwd).resolve():
            rated = paths_rating(repo, head, base, str(named))
    raised = recorded_raises(trusted)
    # A raise recorded on the PR needs a review at light whatever the paths' floor: no gates-alone relief.
    raise_note = (f" (a record on the PR carries raise={','.join(raised)}, so the change needs a review at depth light "
                  "or above whatever its paths' floor)") if raised else ""
    gates_alone = bool(rated and rated[2] and rated[1] == "none" and not raised)
    # Floor none, but against the clone's own ref: the relief needs GitHub's tip, so say how to get it.
    unpinned_none = bool(rated and not rated[2] and rated[1] == "none" and not raised)
    hint = (f"; the head's depth floor is none, but the review is waived only against the tip of {base} GitHub "
            f"names, which this clone does not hold: fetch it (`git fetch origin {base}`) and merge again"
            + (", or record it with skills/review/scripts/verdict.sh <pr> --tier routine" if rated[0] == "routine"
               else "")) if unpinned_none else ""
    problems, review = [], {}
    if rated is None:
        problems.append(f"no local clone of {repo} holds the head {head} and a copy of {base or 'its default branch'}, "
                        f"so the head's tier and depth floor cannot be checked: merge from a clone of it (here, or "
                        f"{cloud_clone}) after `git fetch origin {base or '<default branch>'} {head}`")
    for kind in ("gates", "review"):
        if kind == "review" and gates_alone:
            # Floor none on GitHub's tip: no review is needed. The newest trusted review record still holds the merge
            # unless it is an unedited, well-formed success, or a record for an older head: an edited, malformed or
            # failing one holds it, as it does on every other path.
            if "review" in newest:
                why, fields = record_problem(kind, newest[kind], head, trusted)
                if why and not fields.get("older"):
                    problems.append(f"{why}; the paths need no review, but this review record holds the merge: "
                                    f"record it again with {PRODUCER[kind]}, or delete it if no reviewer ran")
            continue
        if kind not in newest:
            extra = f" (markers by {', '.join(sorted(ignored[kind]))} do not count)" if ignored[kind] else ""
            problems.append(f"no {kind} record{extra}; record it with {PRODUCER[kind]}" + (hint + raise_note
                                                                                        if kind == "review" else ""))
            continue
        why, fields = record_problem(kind, newest[kind], head, trusted)
        if why:
            problems.append(f"{why}; record it again with {PRODUCER[kind]}" + (raise_note if kind == "review" else ""))
        elif kind == "review":
            review = fields
    if not problems and review and rated:
        tier, floor = rated[0], rated[1]
        if raised and DEPTH[floor] < DEPTH["light"]:
            floor = "light"
        if RANK[review["tier"]] < RANK[tier]:
            problems.append(hint.lstrip("; ") if unpinned_none and review["tier"] == "routine" else
                            f"the review is {review['tier']} tier, but the head's paths make it {tier} "
                            "(skills/review/scripts/tier.sh); review it at that tier")
        elif (DEPTH[review["depth"]] < DEPTH[floor]
              and review.get("override") != review["depth"]):
            problems.append(f"the review is depth {review['depth']}, but the head's paths need depth {floor} "
                            f"(skills/review/scripts/plan.py){raise_note}; review it at that depth")
        elif review.get("override") == "none" and "owner" not in review["bases"] and (raised or rated[3]
                                                                                    or not rated[2]):
            # No reviewer by the lead's reason alone: only where nothing keeps one, read against GitHub's tip.
            why = ("a record on the PR carries raise=" + ",".join(raised) if raised else
                   "the head's paths keep a lens below the floor (the built-in floor, or a REVIEW.md `## Sensitive` "
                   "line without `; waivable`)" if rated[3] else
                   f"the paths were rated against this clone's own origin/{base}, not the tip GitHub names")
            problems.append(f"the review record sets no reviewer by the lead's reason alone, but {why}: review it, or "
                            "record the owner's words (verdict.sh --depth none --owner)")
    if problems:
        return f"refused merging PR {number} of {repo} at head {head}: " + "; ".join(problems), head
    if require_named and not expected:
        return (f"PR {number} of {repo} has both records on head {head}: repeat the merge with "
                f"`expectedHeadSha: {head}`, so GitHub refuses it if the head moves first"), head
    return "", head


def text_rule(command: str) -> tuple[str, str]:
    """(deny reason, rule id) for a Bash command, from its text alone; ('', '') when it passes."""
    for rule, what, pattern, kind in MENTIONS:
        if pattern.search(command):
            return (f"refused a Bash command whose text mentions {what} (rule `{rule}`); it reads the text, not "
                    "the shell, so a mention counts as a call. " + ADVICE[kind].format(merge_sh=MERGE_SH) + " "
                    + MENTION_ONLY + " " + FRICTION_LINE.format(friction=FRICTION)), rule
    return "", ""


def tool_input(event: dict) -> dict:
    data = event.get("tool_input")
    return data if isinstance(data, dict) else {}


def decide(event: dict) -> tuple[str, str]:
    """(deny reason, rule id) for one tool call; ('', '') when it passes."""
    _deadline[0] = time.monotonic() + BUDGET
    tool = event.get("tool_name") or ""
    data = tool_input(event)
    if re.fullmatch(r"mcp__.+__enable_pr_auto_merge", tool):
        return "refused enabling auto-merge: " + AUTO_MERGE, "auto-merge"
    if re.fullmatch(r"mcp__.+__merge_pull_request", tool):
        owner, name, number = data.get("owner"), data.get("repo"), data.get("pullNumber")
        repo = f"{owner}/{name}" if isinstance(owner, str) and isinstance(name, str) and owner and name else None
        ref = (str(int(number)) if isinstance(number, (int, float)) and not isinstance(number, bool)
               else number if isinstance(number, str) and number.isdigit() else None)
        expected = data.get("expectedHeadSha")
        reason = check_merge(repo, ref, expected if isinstance(expected, str) and expected else None,
                             event.get("cwd") or os.getcwd())[0]
        return reason, "merge-records" if reason else ""
    if tool == "Bash":
        command = data.get("command")
        return text_rule(command if isinstance(command, str) else "")
    return "", ""


def note_refusal(rule: str) -> None:
    """Note the refusal in the friction log: the guard and the rule only. Never fails, never reaches the network."""
    try:
        runpy.run_path(str(FRICTION), run_name="friction")["record_refusal"]("merge-guard", rule)
    except Exception:  # noqa: BLE001 -- the log is a courtesy; the decision stands without it
        pass


def check_mode(argv: list[str]) -> int:
    """`--check <owner>/<repo>#<n>` or `--check <n>`: 0 and the head on stdout when a merge naming it may go."""
    m = re.fullmatch(r"(?:([^/\s#]+/[^/\s#]+)#)?(\d+)", argv[1]) if len(argv) == 2 else None
    if not m:
        print("usage: merge-guard.py --check <owner>/<repo>#<n> | <n>", file=sys.stderr)
        return 2
    _deadline[0] = time.monotonic() + BUDGET
    repo = m.group(1) or origin_repo(os.getcwd())
    try:
        reason, head = check_merge(repo, m.group(2), None, os.getcwd(), require_named=False)
    except Unreadable as exc:
        reason, head = f"refused: it cannot read the PR's head or comments, so it fails closed ({exc})", ""
    except Exception as exc:  # noqa: BLE001 -- fail closed
        reason, head = f"refused: the merge guard failed ({exc!r}), so it fails closed", ""
    if reason:
        print(f"merge-guard: {reason}.", file=sys.stderr)
        return 1
    print(head)
    return 0


def main() -> int:
    if sys.argv[1:2] == ["--check"]:
        return check_mode(sys.argv[1:])
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except (ValueError, RecursionError):  # unreadable (nested too deep, a huge number): fail closed for a merge
        if re.search(r'"tool_name"\s*:\s*"mcp__[^"]*__(?:merge_pull_request|enable_pr_auto_merge)"', raw):
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": "Merge guard: refused: the call's input cannot be read, so it "
                                            "fails closed."}}))
            note_refusal("guard-error")
        return 0
    if not isinstance(event, dict):
        return 0
    if not isinstance(event.get("cwd"), str):
        event["cwd"] = os.getcwd()
    try:
        reason, rule = decide(event)
    except Unreadable as exc:
        reason, rule = (f"refused the merge: it cannot read the PR's head or comments, so it fails closed "
                        f"({exc}). Retry once GitHub answers"), "unreadable"
    except Exception as exc:  # noqa: BLE001 -- a guard bug must not wave a merge through, nor block a command
        failed = (event.get("tool_name") or "") != "Bash"
        reason = f"refused: the merge guard failed on this call ({exc!r}), so it fails closed" if failed else ""
        rule = "guard-error"
    if reason:
        note_refusal(rule)
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"Merge guard: {reason}.",
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
