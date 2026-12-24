#!/usr/bin/env python3
"""Posts the review path's two records on a PR, as comments the merge guard reads (cloud/hooks/merge-guard.py).

  record.py gates [--pr <n>] [--unreviewed] [--dry-run] -- <command...>   gate_stamp.sh runs this
  record.py verdict <pr> --file <verifier output> --reviewers "<names>" [--depth <d>] [--reason "<why>"]
                    [--raise <reason>]... [--usage <agent>:<model>:<effort>:<tokens>:<seconds>:<findings>]...
                    [--dry-run]                                     verdict.sh runs this
  record.py verdict <pr> --depth none --reason "<why>" [--dry-run]  no reviewer ran, by the lead's reason

A record's first line is for people; its second is the marker the guard parses:
  <!-- loadout:<gates|review> sha=<head> state=success|failure [tier=..] [reviewed=..] [depth=..] [override=..] -->
A review record's third line is for later analysis, and nothing gates on it; a table of every round follows:
  <!-- loadout:review:round kit=<scripts commit> round=<n> mustfix=<n> nits=<n> preexisting=<n> [lens=<--usage value>]... -->
Records guard against forgetting, not against a dishonest author: the same account posts the change and its records.
"""

from __future__ import annotations

import argparse
import re
import resource
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan as planner  # noqa: E402
from plan import Refused, git, run  # noqa: E402

LIMIT = 60000  # GitHub refuses a comment over 65,536 characters


def fenced(text: str, summary: str) -> list[str]:
    if len(text) > LIMIT:
        text = text[:LIMIT] + "\n[clipped to fit a GitHub comment]"
    fence = "```"
    while fence in text:
        fence += "`"
    return [f"<details><summary>{summary}</summary>", "", f"{fence}text", text.rstrip("\n"), fence, "", "</details>"]


def post(repo: str, pr: str, body: str, dry: bool) -> str:
    if dry:
        print(f"dry-run: would post on {repo}#{pr}:\n{body}", file=sys.stderr)
        return ""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write(body)
    done = run("gh", "api", "-X", "POST", f"repos/{repo}/issues/{pr}/comments", "-F", f"body=@{f.name}",
               "--jq", ".html_url")
    Path(f.name).unlink()
    if done.returncode:
        raise Refused(f"posting the record on PR {pr} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def gates(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="gate_stamp.sh")
    p.add_argument("--pr")
    p.add_argument("--unreviewed", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("command", nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not command:
        raise Refused("usage: gate_stamp.sh [--pr <n>] [--dry-run] -- <command...>")
    repo = planner.repo_name()
    if dirty := git("status", "--porcelain"):
        raise Refused(f"the tree has uncommitted changes, so the result would not be the head's:\n{dirty}")
    head = git("rev-parse", "HEAD")
    if a.pr is None:
        branch = git("symbolic-ref", "--short", "HEAD")
        got = planner.gh(f"repos/{repo}/pulls?head={repo.split('/')[0]}:{branch}&state=open&per_page=1")
        if not got:
            raise Refused("no open PR has this branch as its head: open a draft PR first, or pass --pr")
        a.pr = str(got[0]["number"])
    pr_head = planner.gh(f"repos/{repo}/pulls/{a.pr}")["head"]["sha"]
    if pr_head != head:
        raise Refused(f"PR {a.pr}'s head is {pr_head}, but this clone is at {head}: push or pull first")
    plan, _, records = planner.from_github(a.pr)
    skipped = sorted(unrecorded(records, head)) if plan["floor"] != "none" else []
    if skipped and not a.unreviewed:
        raise Refused(f"gates ran on {', '.join(s[:7] for s in skipped)}, and no review record names it: record "
                      "that round's verdict first (verdict.sh takes a FAIL on an earlier commit), or pass "
                      "--unreviewed if no reviewer ran on it")
    started, before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = b""
    for chunk in iter(lambda: proc.stdout.read(4096), b""):  # type: ignore[union-attr]
        sys.stdout.buffer.write(chunk)
        sys.stdout.flush()
        out += chunk
    code, took = proc.wait(), round(time.monotonic() - started)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = round(after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
    if git("rev-parse", "HEAD") != head or git("status", "--porcelain", "--untracked-files=no"):
        raise Refused("the command moved HEAD or changed tracked files, so its result is not the head's")
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", out.replace(b"\0", b"").decode("utf-8", "replace"))
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    state = "success" if code == 0 else "failure"
    left = f" unreviewed={','.join(skipped)}" if skipped else ""
    body = [f"🤖 Gates: {state}", f"<!-- loadout" f":gates sha={head} state={state}{left} -->",
            f"- Command: `{shlex.join(command)}`", f"- Exit code: {code}, after {took} s, {cpu} CPU s", "",
            *fenced("\n".join(lines[-40:]), f"Output: last {min(40, len(lines))} of {len(lines)} lines")]
    url = post(repo, a.pr, "\n".join(body) + "\n", a.dry_run)
    print(f"\nGates on {head}: {state}, {'recorded ' + url if url else 'not posted'}")
    return code


def merges_only(reviewed: str, head: str, tip: str) -> bool:
    """Whether every commit after `reviewed` that the default branch lacks is a clean merge of it: its tree is what
    git's own merge of its parents gives, so it adds nothing a reviewer did not read."""
    for sha in git("rev-list", f"{reviewed}..{head}", f"^{tip}").split():
        parents = git("rev-list", "--parents", "-n1", sha).split()[1:]
        if len(parents) != 2 or not planner.is_ancestor(parents[1], tip):
            return False
        done = run("git", "merge-tree", "--write-tree", *parents)
        if done.returncode or done.stdout.split()[0] != git("rev-parse", f"{sha}^{{tree}}"):
            return False
    return True


def counts(text: str, ran: set[str]) -> dict[str, list[int]]:
    """[must-fix, nits, pre-existing] the verifier kept: in all under "", per reviewer in `ran` its `- lens:` line
    names, and under "?" when it names none. A finding is a `### ` block under its `## ` heading, outside fences."""
    found: dict[str, list[int]] = {"": [0, 0, 0]}
    names = {"must-fix": 0, "nits": 1, "pre-existing": 2}
    key = at = None
    fence = False
    for ln in text.split("\n"):
        if ln.startswith("```"):
            fence = not fence
        elif fence:
            continue
        elif ln.startswith("## "):
            key, at = names.get(ln[3:].strip().lower()), None
        elif ln.startswith("### ") and key is not None:
            found[""][key] += 1
            found.setdefault("?", [0, 0, 0])[key] += 1  # until its lens line names a reviewer
            at = key
        elif at is not None and (m := re.match(r"-\s*\**lens(?:es)?\**:(.+)", ln.strip(), re.I)):
            hit = {n.split(":")[-1] for n in re.findall(r"[\w.:-]+", m[1].lower())} & ran
            for name in hit:
                found.setdefault(name, [0, 0, 0])[at] += 1
            found["?"][at] -= bool(hit)
            at = None
    if not any(found.get("?", [])):
        found.pop("?", None)
    return found


def version(model: str) -> str:
    """`opus-5.6` from any way a harness names it (`claude-opus-5-6[1m]`, `Opus 5.6`); refuses a name with no version."""
    name = re.sub(r"\[.*\]$", "", model.strip().lower()).replace(" ", "-").removeprefix("claude-")
    if not re.search(r"\d", name):
        raise Refused(f"--usage model {model!r} names no version: give the one the agent ran on, such as opus-5.6")
    return re.sub(r"(?<=-\d)-(?=\d{1,2}(?:-|$))", ".", name)


def usage(specs: list[str], ran: set[str]) -> list[list[str]]:
    """The --usage values, as the harness printed them when each agent returned; seconds are its ms / 1000.
    `<agent>:none` says its result showed no usage. Every agent in --reviewers needs one, so none is left out unseen."""
    out = []
    for spec in specs:
        parts = spec.replace(",", "").split(":")
        if len(parts) == 6:
            parts[1] = version(parts[1])
        try:
            parts[3:] = [str(round(float(x))) for x in parts[3:]]
        except (ValueError, OverflowError):
            parts = [""]
        if parts[0] not in ran or len(parts) not in (2, 6) or len(parts) == 2 and parts[1] != "none" or not all(
                re.fullmatch(r"[\w.-]+", x) for x in parts):
            raise Refused(f"--usage {spec!r}: give <agent>:<model>:<effort>:<tokens>:<seconds>:<findings>, or "
                          "<agent>:none, for an agent in --reviewers")
        out.append(parts)
    if missing := sorted(ran - {u[0] for u in out}):
        raise Refused(f"no --usage for {', '.join(missing)}: pass each agent's tokens and seconds from its result, "
                      "or <agent>:none if it showed none")
    return out


def unrecorded(records: list[dict], *now: str) -> set[str]:
    """Earlier gated heads, red ones too, that no review record names, nor a gates record as left unreviewed."""
    marks = [m[1] for c in records if (m := planner.marker(c))]
    named = {m.get("reviewed") for m in marks} | {m.get("sha") for m in marks if "reviewed" in m} | set(now)
    named |= {s for m in marks for s in m.get("unreviewed", "").split(",")}
    return {m["sha"] for m in marks if "reviewed" not in m} - named


def lenses(body: str) -> list[list[str]]:
    """The --usage values a record's third line carries."""
    third = (body.split("\n") + ["", "", ""])[2]
    return [v.split(":") for v in re.findall(r"\blens=(\S+)", third)] if "loadout:review:round" in third else []


def row(*cells: object) -> str:
    return "| " + " | ".join(map(str, cells)) + " |"


def rows(tag: str, used: list[list[str]], ran: set[str], found: dict[str, list[int]]) -> tuple[list[str], list[int]]:
    """One round's table rows and its [tokens, seconds]: each reviewer's cost, its reported count and what the
    verifier kept of it, then a total whose kept counts are the verifier's own sections, so a shared finding counts once."""
    got = {u[0]: u for u in used if len(u) == 6}
    out = []
    for name in [*dict.fromkeys(u[0] for u in used), *sorted(ran - {u[0] for u in used})]:
        u = got.get(name)
        cost = [u[1].replace("-", " ").capitalize(), u[2], f"{int(u[3]):,}", u[4]] if u else ["not recorded", "", "", ""]
        out.append(row(tag, name, *cost, u[5] if u and name != planner.VERIFIER else "", *found.get(name, [0, 0, 0])))
    total = [sum(int(u[i]) for u in got.values()) for i in (3, 4)]
    said = sum(int(u[5]) for u in got.values() if u[0] != planner.VERIFIER)
    note = f" ({len(got)} of {len(ran)} recorded)" if len(got) < len(ran) else ""
    cost = [f"{total[0]:,}", total[1], said] if got else ["", "", ""]
    if "?" in found:
        out.append(row(tag, "no reviewer named", "", "", "", "", "", *found["?"]))
    return [*out, row(tag, f"Total{note}", "", "", *cost, *found[""])], total


def round_line(text: str, reviewed: str, depth: str, records: list[dict], used: list[list[str]] | None,
               ran: set[str]) -> list[str]:
    """The record's third line and its table of every round on the way to `reviewed`, each rebuilt from its first
    record; a re-record of the same reviewed commit keeps its round and its agents' usage."""
    here = Path(__file__).resolve().parent
    kit = run("git", "-C", str(here), "rev-parse", "HEAD").stdout.strip() or "unknown"
    first: dict[str, dict] = {}
    for c in records:
        m = planner.marker(c)
        if m and m[0] == "review" and m[1].get("depth") != "none" and (r := m[1].get("reviewed", "")) \
                and r not in first and planner.is_ancestor(r, reviewed):
            first[r] = {**c, "depth": m[1].get("depth", "")}
    again = first.pop(reviewed, None)
    if used is None:
        used = lenses(again["body"]) if again else []
    found = counts(text, ran)
    n = len(first) + 1
    pairs = [f"kit={kit}", f"round={n}", *(f"{k}={v}" for k, v in zip(("mustfix", "nits", "preexisting"), found[""])),
             *(f"lens={':'.join(u)}" for u in used)]
    table, spent = [], []
    for i, c in enumerate(first.values(), 1):
        shown = re.search(r"<summary>Verifier output</summary>\n\n(`{3,})text\n(.*?)\n\1\n", c["body"], re.S)
        u = lenses(c["body"])
        names = {x[0] for x in u}
        spent.append(rows(f"{i}, {c['depth']}", u, names, counts(shown[2] if shown else "", names)))
    spent.append(rows(f"{n}, {depth}", used, ran, found))
    table = [r for lines, _ in spent for r in lines]
    if n > 1:
        table.append(row("All rounds", "", "", "", f"{sum(t[0] for _, t in spent):,}", sum(t[1] for _, t in spent),
                         "", "", "", ""))
    head = "| Round | Reviewer | Model | Effort | Tokens | Seconds | Reported | Must-fix | Nits | Pre-existing |"
    return [f"<!-- loadout:review:round {' '.join(pairs)} -->", "", head, "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
            *table]


def verdict(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="verdict.sh")
    p.add_argument("pr")
    p.add_argument("--file")
    p.add_argument("--reviewers", default="")
    p.add_argument("--depth")
    p.add_argument("--reason")
    p.add_argument("--raise", dest="raises", action="append")
    p.add_argument("--usage", action="append", default=[])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    plan, _, records = planner.from_github(a.pr, a.depth, a.reason, a.raises)
    head, tier, depth = plan["head"], plan["tier"], plan["depth"]
    marker = f"tier={tier}"
    lines = []
    if depth == "none":
        if a.file or a.reviewers or a.usage:
            raise Refused("a round of depth none ran no reviewer: it takes no --file, --reviewers or --usage")
        state, title, raw, extra = "success", "pass", [], []
        lines.append(f"- No reviewer ran (floor {plan['floor']})")
        marker += f" reviewed={head}"
    else:
        if not a.file:
            raise Refused("--file is the verifier's output, and --reviewers every agent that ran")
        text = Path(a.file).read_text(encoding="utf-8")
        result, reviewed, _ = planner.read_output(text)
        full = git("rev-parse", "--verify", f"{reviewed}^{{commit}}")
        earlier = result == "FAIL" and full != head and planner.is_ancestor(full, head) and not planner.is_ancestor(
            full, plan["tip"])
        if full != head and not earlier and not (planner.is_ancestor(full, head) and merges_only(full, head, plan["tip"])):
            raise Refused(f"the verifier read {full}, and the PR's head {head} adds more than clean merges of the "
                          "default branch: review the new commits")
        ran = set(re.split(r"[,\s]+", a.reviewers)) - {""}
        if earlier:  # that round ran on the earlier commit's plan
            change = planner.Change(plan["tip"], full)
            first = not any(planner.marker(c)[0] == "review" for c in records)
            plan = {**plan, **planner.make_plan(change, planner.prior_round(records, change), first, a.depth,
                                                a.reason, a.raises)}
            tier, depth, marker = plan["tier"], plan["depth"], f"tier={plan['tier']}"
        if missing := sorted(set(plan["agents"]) - ran):
            raise Refused(f"the plan needs {', '.join(missing)}, which --reviewers does not name")
        state, title = ("success", "pass") if result == "PASS" else ("failure", "fail")
        marker += f" reviewed={full}"
        raw = ["", *fenced(text, "Verifier output")]
        again = full != head and not earlier and any((m := planner.marker(c)) and m[1].get("reviewed") == full
                                                      for c in records)  # a clean merge's re-record: no agent ran
        extra = round_line(text, full, depth, records, None if again and not a.usage else usage(a.usage, ran), ran)
        if again and not a.usage:
            lines.append(f"- Re-recorded on {head}, a clean merge of the default branch: no reviewer ran")
        head = full if earlier else head
    marker += f" depth={depth}" + (f" override={depth}" if plan["set"] else "")
    if plan["set"]:
        lines.append(f"- Depth set to {depth}: \"{plan['reason']}\"")
    if plan["raise"]:
        lines.append(f"- Raised for: {', '.join(plan['raise'])}")
    body = [f"🤖 Review: {title} ({tier} tier)", f"<!-- loadout:review sha={head} state={state} {marker} -->",
            *extra, *([""] if extra and lines else []), *lines, *raw]
    url = post(plan["repo"], plan["pr"], "\n".join(body) + "\n", a.dry_run)
    print(f"Review on {head}: {title}, {'recorded ' + url if url else 'not posted'}")
    return 0 if state == "success" else 1


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["gates"]:
            return gates(argv[1:])
        if argv[:1] == ["verdict"]:
            return verdict(argv[1:])
        print(__doc__, file=sys.stderr)
        return 2
    except (Refused, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
