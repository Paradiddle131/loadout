#!/usr/bin/env python3
"""Plans a review round from a PR's paths and the repo's policy: its depth, its lenses in order and each lens's effort.

  plan.py [--pr <n>] [--depth none|light|focused|full] [--reason "<why>"] [--owner "<the owner's words>"]
          [--raise <reason>]... [--json]
      the lead's preview: what verdict.sh will require of the round it records for PR <n> (the current branch's
      open PR when --pr is left out); --depth raises the depth, never lowers it below the floor, unless --reason gives
      the lead's own reason for that depth (its judgment of the change's risk) or --owner quotes the owner's
      instruction that set it: either sets the depth --depth names, none, light, focused or full, on any path, but
      the lead's reason alone sets none only where lead_may_skip allows; --raise names what the paths cannot show and
      adds the one lens that reason calls for (RAISES below).
  plan.py record --pr <n> [--depth <d>] [--reason "<why>"] [--owner "<words>"] [--raise <reason>]...
                 --reviewers <names> --lens "<name> ... effort=<e> ..."... [--accept "<ID>: <reason>"]...
                 [--owner-accepts "<the owner's words>"] [--file <f>]
      what verdict.sh runs: the same plan, then refuses a reviewer set missing a planned lens or the verifier, or a
      planned lens run below its planned effort (a set none takes no reviewer); checks each --accept against the
      verifier's output in --file (acceptances); prints the marker's depth and the round line's pairs.
  plan.py floor --base <ref> --head <ref>
      what the merge guard runs, like tier.sh: the tier and the depth floor of the paths, from a local clone, then
      `kept <lenses>` (or `kept none`): what a set depth keeps on them (Change.kept).
  plan.py raises [--raise <reason>]...
      what gate_stamp.sh runs: checks each reason against RAISES and prints them, deduplicated and comma-joined (an
      empty line for none), for the gates record's `raise=`.

The preview and the record read the same inputs the same way, and neither takes a base, a head, a reviewed commit
or a prior output from the lead: no option can change what verdict.sh records except to raise it, but for a set
depth (`--reason` or `--owner`), which sets the depth named and is recorded with its reason or the owner's words, and an
acceptance (`--accept`, with `--owner-accepts` where the lead's reason cannot accept), recorded with its reason and the
harm it accepts.

Inputs, where each is read from, who controls it, and how a lead-controlled one can only raise the plan (a set
depth aside):

| Input | Read from | Controlled by | Enforcement |
|---|---|---|---|
| PR head | `gh api repos/<r>/pulls/<n>`, `.head.sha` | GitHub's PR API | fetched by that sha; the checkout, `HEAD` and local branches are never read |
| Default branch name | the same answer, `.base.repo.default_branch` | GitHub's PR API | `origin/HEAD` and local branch names are never read |
| Default branch tip | `gh api repos/<r>/branches/<name>`, `.commit.sha`; then `git fetch --force origin +refs/heads/<name>:refs/remotes/origin/<name>` | GitHub (the sha), the remote (the objects) | the forced fetch overwrites a locally moved ref; a fetched tip other than GitHub's sha refuses |
| Changed paths | `git diff --name-only --no-renames $(git merge-base <tip> <head>) <head>` | the two shas above | computed from content-addressed commits only |
| Policy | `REVIEW.md` at the tip, parsed by tiers.py (tier.sh's parser), and the tip's instruction imports | the default branch on the remote | the change's own `REVIEW.md` is never read; an unparsable one rates every path sensitive; no line lowers a path below the built-in floor or below `## Sensitive` |
| Previous round | `gh api repos/<r>/issues/<n>/comments`, paged by hand: the newest review-marker comment by the owner, a member or a collaborator | a trusted record on the PR | used only when unedited, in verdict.sh's exact shape, at or above the change's tier and this round's depth, its raw output's header (blocking.py's: its first lines, no other header-shaped line in it) naming its `reviewed=` and its `Blocking:` line readable, and `reviewed=` an ancestor of the head and not of the merge-base; else a first review (the widest plan); an older record is never used in its place; untrusted authors are ignored |
| Answered lenses | that record's `Blocking:` ids, by their first part | a trusted record | a part that names no lens plans correctness-reviewer; the record narrows only when its tier and depth are at least this round's |
| `--depth` | the lead's argument | the lead | the depth is the higher of it and the floor; one below the floor refuses, unless `--reason` or `--owner` is passed |
| `--raise` | the lead's argument, a reason RAISES names | the lead | adds that reason's lens, never removes one; a floor of none becomes light; recorded as `raise=` on the round line; the tier stays the paths' |
| Carried raise | the same comments: the `raise=` pair on the round line (third line) of every gates or review marker comment by the owner, a member or a collaborator | a trusted record on the PR | joined to `--raise` on every round, whatever that record's head, depth or shape and whether it was edited (a raise only adds a lens); a reason RAISES does not name refuses; recorded as `raise=` on the new record, a repost's included; a routine record (`--tier routine`) refuses while one is carried; deleting a record, or editing its `raise=` pair away, hides that record's raise, which the review skill forbids (text only) |
| `--reason` | the lead's argument, its own words on why the depth covers the change's risk | the lead, by the review skill's rule (depth by judgment) | sets the depth to `--depth` exactly, recorded as `override=` with the reason (REASON's shape); below the floor it lowers only the depth's other lenses and so a fix round's scope, never the lenses Change.kept keeps (guardrail-reviewer on sensitive paths and the lenses REVIEW.md names for them, unless every line making a path sensitive carries `; waivable`); none only where lead_may_skip allows (no raise, nothing kept over the whole change); a later round narrows from it only at no greater depth |
| `--owner` | the lead's argument, quoting the owner's instruction | the owner, by the review skill's rule (that the words are the owner's is text only) | sets the depth as `--reason` does, alone or beside it, keeping the same lenses below the floor, but none on any path, whatever is kept or raised; recorded with the quote in its place; needs `--depth`, and never counts as accepting a risk |
| `--accept` | the lead's argument, `<ID>: <reason>` | the lead, by the review skill's rule (accepted risk) | each id on the verifier's `Blocking:` line, each reason in REASON's shape, and none where lead_may_skip refuses unless `--owner-accepts` is given; recorded as `accepted=` and one `- Accepted risk:` line each; the record passes only when every listed id is accepted; what kind of risk may be accepted (never a leak, an access grant or a guardrail's wording) is text only |
| `--owner-accepts` | the lead's argument, quoting the owner's acceptance of the risks `--accept` names | the owner, by the review skill's rule (that the words are the owner's is text only) | only beside `--accept`; one line; recorded as an `- Owner accepts:` line |
| Carried acceptance | on `--repost`, the reposted record's round line `accepted=` and its `- Accepted risk:` and `- Owner accepts:` lines | a trusted record on the PR | each id on the verifier's `Blocking:` line with the same harm and a reason in REASON's shape, and an `- Owner accepts:` line where lead_may_skip refuses; carried as they are; a repost takes no `--accept` or `--owner-accepts` |
| `--reviewers`, `--lens` | the lead's arguments to verdict.sh | the lead | must cover every planned lens and the verifier, each planned lens at its planned effort or above; extra lenses are accepted |
| `--pr` | the lead's argument | the lead | names the PR the record is posted on, so it can only describe that PR |
| Repo (`REVIEW_REPO`, else `origin`'s URL) and the object store | the local clone | the lead | every object is read by a sha GitHub named; the code these scripts run from is stamped as `kit=` on the round line |
| Current branch name | `git symbolic-ref HEAD`, in the preview without `--pr` only | the local clone | used only to find that branch's open PR; `record` always takes `--pr` |

Depths, ranked none < light < focused < full; the floor is the highest depth among the changed paths:
  routine path    none;
  standard path   light, or the `Depth:` line of REVIEW.md;
  sensitive path  focused, or that `Depth:` when higher (tiers.py's built-in floor and REVIEW.md's `## Sensitive`).
  A REVIEW.md line's `; depth: <d>` sets its paths' depth: higher anywhere, lower only on a path that is not
  sensitive (no line lowers a sensitive path, and a `## Sensitive` line below focused makes REVIEW.md unparsable).
  A `## Sensitive` line's `; waivable` lowers no floor: it lets a set depth drop the lenses that line keeps.
Lenses by depth (the tier's set: routine claims-auditor; standard correctness-reviewer; sensitive correctness-reviewer,
guardrail-reviewer and the lenses REVIEW.md names for the changed paths):
  none     no reviewer: gates only, or a set none (recorded with override=none).
  light    one lens and the verifier: correctness-reviewer, or claims-auditor when the tier is routine.
  focused  the tier's set, correctness-reviewer first and alone (`first`), then the rest (`then`) with its findings in
           their briefs.
  full     the tier's set at once.
A raise (`--raise <reason>`, the lead's or a reviewer's judgment that the change touches what its paths cannot show)
adds the one lens RAISES maps its reason to, at the depth the round has anyway (light when the floor is none, where on
a routine change that lens replaces claims-auditor), on the round it is passed to and on every later round of the PR,
once a record carries it (the table's "Carried raise"); it never changes the tier, so the sensitive set and the
sensitive fix-round rule come only from the paths. The review skill's reviewer table names each
reason in its lens's row.
A fix round is a round after the PR's newest trusted review record (the table's "Previous round") whose tier and
depth are at least this round's (a round below either, such as one a set depth made lighter, never narrows a deeper
one); its paths are those changed since that record's `reviewed=` commit that the change still changes. In focused it
runs each lens a must-fix on the record's `Blocking:` line came from (by its id's first part, PREFIX, so a promoted
dismissal `COR-RO-1` is correctness-reviewer's; a part that names no lens, correctness-reviewer), the lenses REVIEW.md
names for its paths, correctness-reviewer when one of its paths is not routine (claims-auditor when all are and
nothing else is planned), and the sensitive set when one of its paths is sensitive.
In light it reruns the one lens; in full, the whole set. The verifier runs on every round with a lens.
Effort per lens, the highest over the round's paths: a REVIEW.md `; effort: <lens>=<level>` on a line matching the
path (raising or lowering it), else high for correctness-reviewer and control-prober at depth full on a sensitive path
that is not prose (*.md, *.txt, licence files), else medium. The verifier is medium unless a line sets it. A lens may
run above its planned effort, never below; the merge guard never reads effort.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blocking  # noqa: E402  (the verifier's `Blocking:` line)
import record  # noqa: E402  (the round's --lens shape)
import tiers  # noqa: E402  (the paths' tiers and REVIEW.md, as tier.sh reads them)

COR, CLM, GRD, CTL, LEAK, TRIM = ("correctness-reviewer", "claims-auditor", "guardrail-reviewer", "control-prober",
                                  "leak-hunter", "scope-trimmer")
VERIFIER = "finding-verifier"
LENSES = [COR, CLM, GRD, CTL, LEAK, TRIM]
PREFIX = {"COR": COR, "CLM": CLM, "GRD": GRD, "CTL": CTL, "LEAK": LEAK, "TRIM": TRIM}
TIER_SET = {"routine": [CLM], "standard": [COR], "sensitive": [COR, GRD]}
# What a raise names (the review skill's reviewer table, "Added for"), and the one lens each calls for.
RAISES = {"personal-data": LEAK, "access": GRD, "spend": GRD, "guardrail": GRD, "guardrail-check": CTL,
          "security": CTL, "scorer": CTL, "question-set": CTL, "scope": TRIM}
DEPTHS = tiers.DEPTHS
DRANK = {d: i for i, d in enumerate(DEPTHS)}
ERANK = {e: i for i, e in enumerate(tiers.EFFORTS)}
HIGH_ON_CODE = {COR, CTL}
TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
MARKER = re.compile(r"<!-- loadout:review((?: [a-z]+=[^\s=]+)+) -->")
TITLE = re.compile(r"🤖 Review: (pass|fail) \((routine|standard|sensitive) tier\)")
FIELDS = {"sha", "state", "tier", "reviewed", "depth", "override"}
ROUND = re.compile("<!-- loadout" r":round((?: [a-z]+=[A-Za-z0-9._,:-]+)+) -->")
# A record's raise, read loosely from its third line so a round line out of shape still shows it (merge-guard.py reads
# it the same way): a `raise=` pair on a line that opens a round line.
ROUND_OPEN = re.compile("[ \t]*<!-- loadout" r":round\b")
RAISE_PAIR = re.compile(r"(?:^|\s)raise=([A-Za-z0-9._,:-]+)(?=\s|$)")
RAW = re.compile(r"<details><summary>[^<\n]*</summary>\n\n(?:Clipped[^\n]*\n\n)?(`{3,})text\n(.*?)\1\n\n</details>",
                 re.S)
SHA = re.compile(r"[0-9a-f]{40}")
REVIEWED_SHA = re.compile(r"^[ \t\v\f\r]*Reviewed:[ \t\v\f\r]*`?([0-9a-f]{7,40})`?[ \t\v\f\r]*$")
PROSE = [tiers.glob_re(g) for g in tiers.DEFAULT_ROUTINE]
MAX_PAGES = 30


class Refused(Exception):
    """The plan cannot be made, or a round does not cover it: the reason."""


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), capture_output=True, text=True)


def git(*args: str) -> str:
    done = run("git", *args)
    if done.returncode:
        raise Refused(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def is_ancestor(a: str, b: str) -> bool:
    return run("git", "merge-base", "--is-ancestor", a, b).returncode == 0


def gh(endpoint: str) -> object:
    done = run("gh", "api", endpoint)
    if done.returncode:
        why = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no output"]
        raise Refused(f"cannot read `{endpoint}` from GitHub: {why[0]}")
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise Refused(f"`{endpoint}` answered something that is not JSON") from None


def repo_name() -> str:
    if os.environ.get("REVIEW_REPO"):
        return os.environ["REVIEW_REPO"]
    url = run("git", "remote", "get-url", "origin").stdout.strip()
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/*$", url)
    if not m:
        raise Refused("no origin remote: set REVIEW_REPO=owner/name")
    return m.group(1)


def current_pr(repo: str) -> str:
    branch = run("git", "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    got = gh(f"repos/{repo}/pulls?head={repo.split('/')[0]}:{branch}&state=open&per_page=1") if branch else []
    if not isinstance(got, list) or not got or not isinstance(got[0], dict):
        raise Refused("no open PR for the current branch: pass --pr <n>")
    return str(got[0].get("number"))


# The change: its paths and the policy at the default branch's tip.


class Change:
    def __init__(self, base: str, head: str) -> None:
        try:
            self.mb, self.paths = tiers.changed(base, head)
        except RuntimeError as exc:
            raise Refused(str(exc)) from None
        if not self.paths:
            raise Refused(f"{head} changes nothing against {base}")
        self.base, self.head = base, head
        self.rules, self.broken = tiers.load_rules(base, prog="plan.py")
        try:
            imported = tiers.imports(base)
        except RuntimeError as exc:
            raise Refused(str(exc)) from None
        self.rated = tiers.rate(self.paths, self.rules, self.broken, imported)
        self.tier = tiers.top_tier(self.rated)
        self.floor = max((self.depth_of(p) for p in self.paths), key=DRANK.get)

    def depth_of(self, path: str) -> str:
        r, default = self.rated[path], self.rules["depth"]
        if r["tier"] == "routine":
            base = "none"
        elif r["tier"] == "standard":
            base = default or "light"
        else:
            base = max("focused", default or "focused", key=DRANK.get)
        if not r["depths"]:
            return base
        line = max(r["depths"], key=DRANK.get)
        if r["tier"] == "sensitive":  # raise only: the built-in floor and `## Sensitive` hold
            return max(base, line, key=DRANK.get)
        return line

    def tier_of(self, paths: list[str]) -> str:
        return max((self.rated[p]["tier"] for p in paths), key=tiers.RANK.get)

    def named(self, paths: list[str]) -> set[str]:
        return {x for p in paths for x in self.rated[p]["lenses"]}

    def kept(self, paths: list[str]) -> set[str]:
        """The lenses a set depth keeps below the floor: on each sensitive path, guardrail-reviewer and the lenses its
        REVIEW.md lines name, unless every line that makes it sensitive carries `; waivable` (tiers.py's `waived`)."""
        return {x for p in paths if self.rated[p]["tier"] == "sensitive" and not self.rated[p]["waived"]
                for x in [GRD, *self.rated[p]["held"]]}

    def tier_set(self, paths: list[str]) -> set[str]:
        top = self.tier_of(paths)
        return set(TIER_SET[top]) | (self.named(paths) if top == "sensitive" else set())

    def effort(self, lens: str, paths: list[str], depth: str) -> str:
        def one(p: str) -> str:
            r = self.rated[p]
            set_by = [e[lens] for e in r["efforts"] if lens in e]
            if set_by:
                return max(set_by, key=ERANK.get)
            code = not any(g.match(p) for g in PROSE)
            deep = depth == "full" and lens in HIGH_ON_CODE and r["tier"] == "sensitive" and code
            return "high" if deep else "medium"
        return max((one(p) for p in paths), key=ERANK.get)


# The PR's newest trusted review record.


def body_lines(c: dict) -> list[str]:
    return (c.get("body") or "").replace("\r\n", "\n").split("\n")


def newest_review(comments: list[dict]) -> dict | None:
    """The newest comment whose second line opens a review marker, by the owner, a member or a collaborator."""
    newest = None
    for c in sorted(comments, key=lambda c: (str(c.get("created_at")), c.get("id") or 0)):
        lines = body_lines(c)
        if (len(lines) > 1 and re.match(r"\s*<!-- loadout:review\b", lines[1])
                and c.get("author_association") in TRUSTED):
            newest = c
    return newest


def record_fields(c: dict) -> dict | None:
    """The marker's fields, and `round` (the round line's), of a record in verdict.sh's exact shape; else None."""
    if c.get("updated_at") != c.get("created_at"):
        return None
    lines = body_lines(c)
    m = MARKER.fullmatch(lines[1].strip()) if len(lines) > 1 else None
    title = TITLE.fullmatch(lines[0].strip())
    if not m or not title:
        return None
    pairs = [kv.split("=", 1) for kv in m.group(1).split()]
    f = dict(pairs)
    if (len(f) != len(pairs) or not {"sha", "state", "tier", "reviewed"} <= set(f) <= FIELDS
            or not SHA.fullmatch(f["sha"]) or not SHA.fullmatch(f["reviewed"]) or f["tier"] not in tiers.RANK
            or f.get("depth", "none") not in DEPTHS or f["state"] not in ("success", "failure")
            or {"pass": "success", "fail": "failure"}[title.group(1)] != f["state"] or title.group(2) != f["tier"]):
        return None
    rl = ROUND.fullmatch(lines[2].strip()) if len(lines) > 2 else None
    f["round"] = dict(kv.split("=", 1) for kv in rl.group(1).split() if not kv.startswith("lens=")) if rl else {}
    return f


# The lines verdict.sh writes under the marker of a round whose depth was set: the basis each one names.
BASIS = {"owner": re.compile(r"- Owner override: depth (light|focused|full), "),
         "lead": re.compile(r"- Lead depth: depth (light|focused|full), ")}


def carried_bases(c: dict, depth: str) -> list[str]:
    """What set the depth of record `c`, from its lines below the round line: `lead`, `owner` or both, so a repost
    names the same basis (the merge guard follows its link to the line); `owner` when it names neither, as before."""
    found = [k for k, rx in BASIS.items() for ln in body_lines(c)[3:]
             if (m := rx.match(ln.strip())) and m.group(1) == depth]
    return sorted(set(found)) or ["owner"]


def carried_raises(comments: list[dict]) -> list[str]:
    """The raise reasons any trusted record of the PR carries: a `raise=` pair on the round line of every gates or
    review marker comment by the owner, a member or a collaborator, whatever its head, its shape or its edits (a raise
    only adds a lens, so a record that does not count for anything else still keeps its raise)."""
    found: set[str] = set()
    for c in comments:
        lines = body_lines(c)
        if (len(lines) > 2 and c.get("author_association") in TRUSTED
                and re.match(r"\s*<!-- loadout:(?:gates|review)\b", lines[1]) and ROUND_OPEN.match(lines[2])):
            for m in RAISE_PAIR.finditer(lines[2]):
                found |= {r for r in m.group(1).split(",") if r}
    if unknown := sorted(found - set(RAISES)):
        raise Refused(f"a record on the PR raises {unknown[0]!r}, which names no reason this kit knows (one of "
                      f"{', '.join(RAISES)}): nobody drops a raise a round has run with (the review skill, step 1), "
                      "so post the round anew from a kit that knows it, or ask the owner")
    return sorted(found)


def prior_round(c: dict | None, change: Change) -> tuple[str, list[dict], str] | None:
    """(reviewed commit, its must-fix items, its depth) when `c` can start a fix round of `change`; else None.

    A record below the change's tier (a routine one included) never starts one: it reviewed less than the change now
    needs.
    """
    f = record_fields(c) if c else None
    if not f or tiers.RANK[f["tier"]] < tiers.RANK[change.tier] or f.get("depth") not in DRANK:
        return None
    raw = RAW.search("\n".join(body_lines(c)))
    if not raw:
        return None
    text = raw.group(2)
    # The header verdict.sh read: the output's first lines. blocking.read refuses any other header-shaped line, so the
    # header's `Reviewed:` line is the output's only one, and the reviewed-mismatch test pins that it names the record's.
    try:
        items = blocking.read(text)
        named = REVIEWED_SHA.match(blocking.header(text.split("\n"))[1][1])
    except ValueError:
        return None
    if not named or not f["reviewed"].startswith(named.group(1)):
        return None
    reviewed = f["reviewed"]
    if (run("git", "cat-file", "-e", f"{reviewed}^{{commit}}").returncode or reviewed == change.head
            or not is_ancestor(reviewed, change.head) or is_ancestor(reviewed, change.mb)):
        return None
    return reviewed, items, f["depth"]


# The plan.


def ordered(lenses: set[str]) -> list[str]:
    return sorted(lenses, key=lambda x: (LENSES.index(x) if x in LENSES else len(LENSES), x))


def one_line(text: str) -> bool:
    return bool(text.strip()) and not any(x in text for x in ("\n", "\r", "-->")) and len(text) <= 300


def owner_quote(quote: str | None, want: str | None) -> str | None:
    """The owner's words, checked: one line, setting the depth --depth names; None when there are none. They set a
    depth only, never accept a risk: that is --owner-accepts (acceptances)."""
    if quote is None:
        return None
    if not one_line(quote):
        raise Refused("--owner quotes the owner's instruction: one line of at most 300 characters, without `-->`")
    if want not in DEPTHS:
        raise Refused("--owner sets the depth --depth names (none, light, focused or full); the owner's acceptance of "
                      "a risk is --owner-accepts")
    return quote


# REASON: what a lead's --reason must be to set a depth. One line of at most 300 characters without `-->`, of at
# least REASON_WORDS words, REASON_CONTENT distinct ones off REASON_FILLER: what the change touches and why the depth
# covers its risk ("test-only: adds two cases, no script or hook changes"), never a bare "light is enough" or "small
# change".
# Like a must-fix's harm (blocking.py), the check catches a forgotten reason, not a weak or false one.
REASON_WORDS, REASON_CONTENT = 4, 2
REASON_FILLER = blocking.FILLER | {
    "a", "an", "the", "this", "that", "it", "its", "is", "be", "are", "so", "and", "or", "of", "to", "for", "here",
    "just", "only", "enough", "fine", "ok", "okay", "lgtm", "good", "looks", "small", "minor", "trivial", "simple",
    "safe", "low", "risk", "change", "changes", "review", "reason", "depth", "light", "focused", "full", "lead",
    "judgment", "judgement", "my", "i", "think", "seems", "should", "do"}


def reason_shaped(reason: str) -> bool:
    """Whether `reason` meets REASON's shape (above)."""
    words = [w.strip("`*_.,;:()[]\"'!?").lower() for w in reason.split()]
    words = [w for w in words if w]
    content = {w for w in words if w not in REASON_FILLER}  # distinct: a word repeated counts once
    return bool(one_line(reason) and not re.fullmatch(r"\s*<[^<>]*>\s*", reason) and len(words) >= REASON_WORDS
                and len(content) >= REASON_CONTENT)


def lead_reason(reason: str | None, want: str | None) -> str | None:
    """The lead's reason for the depth it set, checked (REASON above); None when it gave none."""
    if reason is None:
        return None
    if not reason_shaped(reason):
        raise Refused(f"--reason is the lead's own words on why this depth covers the change: what it touches and why "
                      f"that is enough, one line of at most 300 characters without `-->`, at least {REASON_WORDS} "
                      f"words and {REASON_CONTENT} distinct ones more than filler (got {reason!r})")
    if want not in DEPTHS:
        raise Refused("--reason sets the depth --depth names: none, light, focused or full")
    return reason


def lead_may_skip(change: Change, raised: set[str]) -> str:
    """'' when the lead's own reason may set no reviewer on `change` (and accept a must-fix's risk), else why not: a
    raise on the round, or a lens a set depth keeps on its paths (Change.kept), over the whole change."""
    if raised:
        return f"the round is raised, which adds {', '.join(ordered(raised))}"
    if kept := change.kept(change.paths):
        return (f"its paths keep {', '.join(ordered(kept))} below the floor (a sensitive path whose REVIEW.md lines do "
                "not all carry `; waivable`, or the built-in floor)")
    return ""


def raised_lenses(raises: list[str] | None) -> tuple[list[str], set[str]]:
    """The raise reasons, checked and deduplicated, and the lenses they call for."""
    reasons = sorted(set(raises or []))
    if unknown := [r for r in reasons if r not in RAISES]:
        raise Refused(f"--raise {unknown[0]!r} names no reason: one of {', '.join(RAISES)} (the review skill's "
                      "reviewer table); a lens for anything else goes in --reviewers")
    return reasons, {RAISES[r] for r in reasons}


def make_plan(change: Change, prior: tuple[str, list[dict], str] | None, want: str | None,
              owner: str | None = None, raises: list[str] | None = None, reason: str | None = None,
              carried: list[str] | None = None) -> dict:
    if want is not None and want not in DEPTHS:
        raise Refused(f"--depth is one of {', '.join(DEPTHS)} (got {want!r})")
    owner = owner_quote(owner, want)
    reason = lead_reason(reason, want)
    set_ = want is not None and (owner is not None or reason is not None)  # the lead's judgment, or the owner's words
    reasons, raised = raised_lenses([*(raises or []), *(carried or [])])  # a raise on a record holds every round
    if set_ and want == "none" and owner is None and (why_not := lead_may_skip(change, raised)):
        raise Refused(f"--depth none by the lead's reason sets no reviewer only where nothing keeps one, but {why_not}: "
                      "set light or deeper with your reason, or pass the owner's words (--owner)")
    floor = max(change.floor, "light", key=DRANK.get) if raised else change.floor  # a raised lens needs a round
    if not set_ and want is not None and DRANK[want] < DRANK[floor]:
        raise Refused(f"--depth {want} is below the floor the paths{' and --raise' if floor != change.floor else ''} "
                      f"set, {floor}: to set a depth below the floor, give your reason (--reason \"<what the change "
                      "touches and why this depth covers its risk>\") or the owner's words (--owner)")
    depth = want if set_ else max(floor, want or "none", key=DRANK.get)
    why = [f"the paths make it {change.tier} with depth floor {change.floor}"]
    why += [f"raised for {r}, which adds {RAISES[r]}" + (", carried from a record on the PR"
                                                          if r in (carried or []) and r not in (raises or []) else "")
            for r in reasons]
    if reason is not None:
        why.append(f"set to {depth} by the lead's judgment: {reason}")
    if set_ and owner is not None:
        why.append(f"set to {depth} by the owner's override")
    elif reason is None and want and want != change.floor:
        why.append(f"raised to {depth}")
    whole = change.tier_set(change.paths)
    light = {CLM} if change.tier == "routine" else {COR}
    paths, since, kind = change.paths, None, "first"
    if prior and DRANK[prior[2]] < DRANK[depth]:
        why.append(f"the previous round ran at {prior[2]}, below {depth}, so this round reviews the whole change")
        prior = None
    if prior:
        fix = [p for p in git("diff", "--name-only", "--no-renames", prior[0], change.head).splitlines()
               if p in change.rated]
        if fix:
            paths, since, kind = fix, prior[0], "fix"
    if depth == "none":
        lenses: set[str] = set()
        why.append("none: no reviewer, by the owner's words" if set_ and owner is not None else
                   "none: no reviewer, by the lead's reason" if set_ else "none: gates only")
    elif depth == "light":
        lenses = set() if raised and change.tier == "routine" else light  # a routine change's raise names its lens
    elif kind == "first" or depth == "full":
        lenses = whole
        if kind == "fix":
            why.append("full: a fix round reruns the whole set")
    else:
        prefixes = {x.strip().split("-", 1)[0] for b in prior[1] for x in b["ids"].split(",") if x.strip()}
        lenses = {PREFIX.get(x, COR) for x in prefixes} | change.named(paths)
        why.append("a fix round: the lenses whose must-fix it answers and those REVIEW.md names for its paths")
        if change.tier_of(paths) != "routine":
            lenses.add(COR)  # code a fix changes is always read for correctness
        lenses = lenses or {CLM}
        if change.tier_of(paths) == "sensitive":
            lenses |= set(TIER_SET["sensitive"])
            why.append("a fix path is sensitive, so the sensitive set runs too")
    # A depth set below the floor, by the lead's reason, the owner's words or both, lowers the depth's other lenses,
    # never these: guardrail-reviewer (which checks that a guardrail-line change cites the owner's answer to a conflict
    # packet) on a round whose paths are sensitive, and every lens a REVIEW.md line names for the round's paths.
    if set_ and depth != "none" and DRANK[depth] < DRANK[floor]:
        kept = change.kept(paths)
        if kept - lenses - raised:
            why.append(f"set below the floor, it keeps {', '.join(ordered(kept))}")
        lenses = lenses | kept
    run_ = ordered(lenses | raised if depth != "none" else lenses)
    first = [COR] if depth == "focused" and COR in run_ and len(run_) > 1 else []
    then = [x for x in run_ if x not in first]
    effort = {x: change.effort(x, paths, depth) for x in run_}
    if run_:
        set_by = [e[VERIFIER] for p in paths for e in change.rated[p]["efforts"] if VERIFIER in e]
        effort[VERIFIER] = max(set_by, key=ERANK.get) if set_by else "medium"
    return {"head": change.head, "tier": change.tier, "floor": change.floor, "depth": depth, "round": kind,
            "since": since, "first": first, "then": then, "verifier": VERIFIER if run_ else "", "effort": effort,
            "planned": run_ + ([VERIFIER] if run_ else []), "override": depth if set_ else None,
            "reason": reason, "owner": owner, "raise": reasons, "carried": sorted(set(carried or [])),
            "lead_may_skip": lead_may_skip(change, raised) == "", "why": why}


def read_pr(repo: str, number: str) -> tuple[Change, list[dict], str]:
    """The change PR `number` holds, rated against its default branch's tip as GitHub names it, and its comments."""
    pr = gh(f"repos/{repo}/pulls/{number}")
    pr = pr if isinstance(pr, dict) else {}
    head = (pr.get("head") or {}).get("sha")
    default = ((pr.get("base") or {}).get("repo") or {}).get("default_branch")
    if not isinstance(head, str) or not SHA.fullmatch(head):
        raise Refused(f"PR {number} in {repo} shows no head commit")
    if not isinstance(default, str) or not re.fullmatch(r"[A-Za-z0-9._/-]+", default) or ".." in default:
        raise Refused(f"PR {number} in {repo} names no default branch")
    branch = gh(f"repos/{repo}/branches/{default}")
    tip = ((branch if isinstance(branch, dict) else {}).get("commit") or {}).get("sha")
    if not isinstance(tip, str) or not SHA.fullmatch(tip):
        raise Refused(f"GitHub names no tip for {default}")
    ref = f"refs/remotes/origin/{default}"
    if run("git", "fetch", "-q", "--force", "origin", f"+refs/heads/{default}:{ref}").returncode:
        raise Refused(f"cannot fetch {default} from origin")
    got = run("git", "rev-parse", "-q", "--verify", f"{ref}^{{commit}}").stdout.strip()
    if got != tip:
        raise Refused(f"origin's {default} is {got or 'missing'} after a forced fetch, but GitHub names {tip}: run "
                      "again, from a clone whose origin is the PR's repo")
    if run("git", "cat-file", "-e", f"{head}^{{commit}}").returncode and run("git", "fetch", "-q", "origin",
                                                                             head).returncode:
        raise Refused(f"the PR's head {head} is not in this clone and cannot be fetched")
    comments: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        got_page = gh(f"repos/{repo}/issues/{number}/comments?per_page=100&page={page}")
        if not isinstance(got_page, list):
            raise Refused(f"the comments of PR {number} came back in an unknown shape")
        comments += [c for c in got_page if isinstance(c, dict)]
        if len(got_page) < 100:
            break
    else:
        raise Refused(f"PR {number} has more than {MAX_PAGES * 100} comments")
    return Change(tip, head), comments, default


# What verdict.sh records.


def check_round(p: dict, reviewers: str, lens_specs: list[str]) -> None:
    """Refuses a reviewer set missing a planned lens or the verifier, or a planned lens run below its effort."""
    try:
        ran = record.names(reviewers)
        specs = {x["name"]: x for x in (record.lens_spec(s) for s in lens_specs)}
    except ValueError as exc:
        raise Refused(str(exc)) from None
    if missing := [x for x in p["planned"] if x not in ran]:
        raise Refused(f"the round's plan ({p['depth']}, {p['round']} round) runs {', '.join(p['planned'])}; "
                      f"--reviewers lacks the planned {', '.join(missing)}: run it, or record no verdict")
    low = [f"{x} ran at {specs[x]['effort']}, planned {e}" for x, e in p["effort"].items()
           if x in specs and ERANK[specs[x]["effort"]] < ERANK[e]]
    if low:
        raise Refused(f"a planned lens ran below its planned effort ({'; '.join(low)}): an effort may be raised, "
                      "never lowered")


ACCEPT = re.compile(r"\s*([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+)\s*:\s*(.*?)\s*", re.S)


def blocking_harms(output: str) -> dict[str, str]:
    """Each id the verifier's `Blocking:` line in `output` lists, with its harm on one line."""
    try:
        items = blocking.read(record.stored(open(output, encoding="utf-8", errors="replace", newline="").read()))
    except (OSError, ValueError) as exc:
        raise Refused(f"--accept cannot read the verifier's `Blocking:` line: {exc}") from None
    return {x.strip(): " ".join(str(b["harm"]).split()) for b in items for x in b["ids"].split(",") if x.strip()}


OWNER_ACCEPTS = re.compile(r'- Owner accepts: by the owner\'s words: ".*\S.*"')


def acceptances(accepts: list[str], output: str | None, owner_accepts: str | None,
                why_not: str) -> tuple[list[str], bool]:
    """The `- Accepted risk:` lines for each `--accept "<ID>: <reason>"`, then the `- Owner accepts:` line when the
    owner's acceptance is given, and whether they cover every id the verifier's `Blocking:` line lists; refuses a
    reason out of REASON's shape, an id that line does not list, and any acceptance where the lead's own reason could
    not set no reviewer (`why_not`, lead_may_skip) unless the owner's acceptance (--owner-accepts) is given. The
    owner's depth words (--owner) never count as it."""
    if owner_accepts is not None and not accepts:
        raise Refused("--owner-accepts quotes the owner's acceptance of the risks --accept names: pass --accept")
    if owner_accepts is not None and not one_line(owner_accepts):
        raise Refused("--owner-accepts quotes the owner's acceptance: one line of at most 300 characters, without "
                      "`-->`")
    if not accepts:
        return [], False
    if not output:
        raise Refused("--accept accepts a must-fix the verifier's output lists: it needs --file")
    if why_not and owner_accepts is None:
        raise Refused(f"--accept on this round needs the owner's acceptance in their words (--owner-accepts), since "
                      f"the lead's own reason could not set no reviewer here: {why_not}")
    harm = blocking_harms(output)
    lines, ids = [], set()
    for spec in accepts:
        m = ACCEPT.fullmatch(spec)
        if not m:
            raise Refused(f"--accept is \"<ID>: <reason>\", an id the verifier's `Blocking:` line lists (got {spec!r})")
        if m.group(1) not in harm:
            raise Refused(f"--accept names {m.group(1)}, which the verifier's `Blocking:` line does not list "
                          f"({', '.join(harm) or 'none'})")
        if not reason_shaped(m.group(2)):
            raise Refused(f"--accept {m.group(1)}: the reason is the lead's own words on why the risk is acceptable: "
                          f"what bounds its worst case, one line of at most 300 characters without `-->`, at least "
                          f"{REASON_WORDS} words and {REASON_CONTENT} distinct ones more than filler (got "
                          f"{m.group(2)!r})")
        ids.add(m.group(1))
        lines.append(f"- Accepted risk: {m.group(1)}: {m.group(2)} (harm: {harm[m.group(1)]})")
    if owner_accepts is not None:
        lines.append(f"- Owner accepts: by the owner's words: \"{owner_accepts}\"")
    return lines, ids == set(harm)


def carried_acceptances(c: dict, output: str | None, why_not: str) -> tuple[list[str], bool]:
    """The reposted record `c`'s own `- Accepted risk:` lines and its `- Owner accepts:` line, for a repost to carry
    as a repost carries the record's override: each id its round line's `accepted=` names, on the verifier's
    `Blocking:` line in `output` with the same harm and a reason in REASON's shape; refused where the lead's reason
    could not accept (`why_not`) and the record quotes no owner's acceptance, or where the lines do not match."""
    named = [x for x in ((record_fields(c) or {}).get("round", {}).get("accepted") or "").split(",") if x]
    if not named:
        return [], False
    if not output:
        raise Refused("--repost of a round that accepted a risk needs the verifier's output (--file)")
    harm = blocking_harms(output)
    body = [ln.strip() for ln in body_lines(c)[3:]]
    lines = []
    for x in dict.fromkeys(named):
        head, tail = f"- Accepted risk: {x}: ", f" (harm: {harm.get(x, '')})"
        got = [ln for ln in body if ln.startswith(head) and ln.endswith(tail)
               and reason_shaped(ln[len(head):-len(tail)])] if x in harm else []
        if len(got) != 1:
            raise Refused(f"the reposted record's accepted={x} has no one `- Accepted risk:` line matching the "
                          "verifier's `Blocking:` line: record the round anew")
        lines.append(got[0])
    owner = [ln for ln in body if OWNER_ACCEPTS.fullmatch(ln)]
    if len(owner) > 1 or (why_not and not owner):
        raise Refused("the reposted record's acceptance needs the owner's acceptance here, and it quotes "
                      f"{'more than one' if owner else 'none'}: record the round anew")
    return lines + owner, set(named) == set(harm)


def print_acceptances(lines: list[str], every: bool) -> list[str]:
    """Prints verdict.sh's `accept` and `acceptall` lines; returns the round line's `accepted=` pair, if any."""
    for ln in lines:
        print(f"accept {ln}")
    if lines:
        print(f"acceptall {'yes' if every else 'no'}")
    ids = [ln.split(":", 2)[1].strip() for ln in lines if ln.startswith("- Accepted risk:")]
    return [f"accepted={','.join(dict.fromkeys(ids))}"] if ids else []


def record_main(a: argparse.Namespace) -> int:
    repo = repo_name()
    change, comments, _ = read_pr(repo, a.pr)
    if not a.routine and tiers.RANK[a.tier] < tiers.RANK[change.tier]:
        raise Refused(f"PR {a.pr}'s paths make it {change.tier}, so --tier {a.tier} is too low (tier.sh lists the "
                      "paths)")
    if a.routine:
        if a.owner is not None or a.reason is not None or a.accept or a.owner_accepts is not None:
            raise Refused("--tier routine runs no reviewer, so it takes no --reason, --owner, --accept or "
                          "--owner-accepts")
        if a.raise_:
            raise Refused("--tier routine runs no reviewer, but --raise calls for one: record the round it plans")
        if carried := carried_raises(comments):
            raise Refused(f"a record on the PR carries raise={','.join(carried)}, which calls for a reviewer, so "
                          "--tier routine cannot record this change: record the round plan.py plans")
        if a.depth not in (None, "none"):
            raise Refused("--tier routine runs no reviewer, so its depth is none")
        if change.floor != "none":
            raise Refused(f"the paths set depth floor {change.floor}: a routine record is for a change whose floor is "
                          "none")
        pairs = ["depth=none", f"floor={change.floor}", "planned=none"]
        print(f"head {change.head}\ntier {change.tier}\ndepth none\npairs {' '.join(pairs)}")
        return 0
    if a.repost:
        reposted = newest_review(comments) or {}
        f = record_fields(reposted)
        planned = (f or {}).get("round", {}).get("planned")
        if not f or f["reviewed"] != a.reviewed or "depth" not in f or not planned:
            raise Refused("--repost posts the PR's newest trusted review record again, and that record must have "
                          "reviewed --reviewed and carry its depth and plan: record the round anew")
        if a.owner is not None or a.reason is not None:
            raise Refused("--repost carries the reposted record's own override, if it has one: pass no --reason or "
                          "--owner")
        if a.raise_:
            raise Refused("--repost carries the reposted record's own raise, if it has one: pass no --raise")
        if a.accept or a.owner_accepts is not None:
            raise Refused("--repost carries the reposted record's own accepted risks and the owner's acceptance, if "
                          "it has them: pass no --accept or --owner-accepts")
        carried = f.get("override")
        if carried == "none":
            raise Refused("the reposted record set no reviewer (override=none): record it anew with --depth none")
        if carried is not None and carried != f["depth"]:
            raise Refused("the reposted record's override= names another depth than its depth=: record the round anew")
        if DRANK[f["depth"]] < DRANK[change.floor] and carried is None:
            raise Refused(f"the reposted round ran depth {f['depth']}, below the floor {change.floor} at the head")
        p = {"planned": [] if planned == "none" else planned.split(","), "effort": {}, "depth": f["depth"],
             "round": "reposted"}
        check_round(p, a.reviewers, [])
        carried_raise = carried_raises(comments)  # the reposted record's own raise, and any other record's
        if unplanned := sorted({RAISES[r] for r in carried_raise} - set(p["planned"])):
            raise Refused(f"a record on the PR carries raise={','.join(carried_raise)}, but the reposted round did not "
                          f"plan {', '.join(unplanned)}: record the round anew")
        pairs = [f"depth={f['depth']}", f"floor={change.floor}", f"planned={planned}"]
        if carried_raise:
            pairs.append(f"raise={','.join(carried_raise)}")
        pairs += print_acceptances(*carried_acceptances(reposted, a.file,
                                                        lead_may_skip(change, raised_lenses(carried_raise)[1])))
        print(f"head {change.head}\ntier {change.tier}\ndepth {f['depth']}\npairs {' '.join(pairs)}")
        if carried is not None:
            print(f"override {carried}")
            for kind in carried_bases(reposted, carried):
                print(f"carries {kind}")
        if reposted.get("html_url"):
            print(f"record {reposted['html_url']}")
        return 0
    p = make_plan(change, prior_round(newest_review(comments), change), a.depth, a.owner, a.raise_, a.reason,
                  carried_raises(comments))
    if p["override"] == "none":  # no reviewer, by the owner's words or the lead's reason: nothing ran to check
        if a.reviewers or a.lens or a.accept or a.owner_accepts is not None:
            raise Refused("--depth none sets no reviewer, so it takes no --reviewers, --lens, --accept or "
                          "--owner-accepts")
    else:
        check_round(p, a.reviewers, a.lens)
    pairs = [f"depth={p['depth']}", f"floor={p['floor']}", f"planned={','.join(p['planned']) or 'none'}"]
    if p["raise"]:
        pairs.append(f"raise={','.join(p['raise'])}")
    pairs += print_acceptances(*acceptances(a.accept, a.file, a.owner_accepts,
                                            lead_may_skip(change, {RAISES[r] for r in p["raise"]})))
    print(f"head {change.head}\ntier {change.tier}\ndepth {p['depth']}\npairs {' '.join(pairs)}")
    if p["override"]:
        print(f"override {p['override']}")
    return 0


def preview_main(a: argparse.Namespace) -> int:
    repo = repo_name()
    change, comments, default = read_pr(repo, a.pr or current_pr(repo))
    p = {"pr": int(a.pr) if a.pr else None, "base": default, "tip": change.base,
         **make_plan(change, prior_round(newest_review(comments), change), a.depth, a.owner, a.raise_, a.reason,
                     carried_raises(comments))}
    if a.json:
        print(json.dumps(p))
        return 0
    for k in ("tier", "floor", "depth", "round"):
        print(f"{k}: {p[k]}")
    if p["override"]:
        by = [x for x, on in (("the lead's reason", p["reason"]), ("the owner's words", p["owner"])) if on]
        print(f"override: depth {p['override']}, by {' and '.join(by)}")
    if p["raise"]:
        print(f"raise: {', '.join(f'{r} ({RAISES[r]})' for r in p['raise'])}")
    if p["carried"]:
        print(f"carried raise: {', '.join(p['carried'])} (from a record on the PR; it holds on every round)")
    print(f"since: {p['since'] or 'none (a first review)'}")
    for k in ("first", "then"):
        shown = ", ".join(f"{x} ({p['effort'][x]})" for x in p[k])
        print(f"{k}: {shown or 'none'}")
    print(f"verifier: {p['verifier'] + ' (' + p['effort'][VERIFIER] + ')' if p['verifier'] else 'none'}")
    print(f"why: {'; '.join(p['why'])}")
    return 0


def raises_main(a: argparse.Namespace) -> int:
    print(",".join(raised_lenses(a.raise_)[0]))
    return 0


def floor_main(a: argparse.Namespace) -> int:
    change = Change(a.base, a.head)
    print(f"{change.tier} {change.floor}")
    print(f"kept {','.join(ordered(change.kept(change.paths))) or 'none'}")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["raises"]:
        p = argparse.ArgumentParser(prog="plan.py raises")
        p.add_argument("--raise", dest="raise_", action="append", default=[])
        a = p.parse_args(argv[1:])
        handler = raises_main
    elif argv[:1] in (["record"], ["floor"]):
        p = argparse.ArgumentParser(prog=f"plan.py {argv[0]}")
        if argv[0] == "record":
            p.add_argument("--pr", required=True)
            p.add_argument("--depth")
            p.add_argument("--owner")
            p.add_argument("--reason")
            p.add_argument("--raise", dest="raise_", action="append", default=[])
            p.add_argument("--reviewers", default="")
            p.add_argument("--lens", action="append", default=[])
            p.add_argument("--reviewed", default="")
            p.add_argument("--tier", choices=list(tiers.RANK), required=True)
            p.add_argument("--routine", action="store_true")
            p.add_argument("--repost", action="store_true")
            p.add_argument("--accept", action="append", default=[])
            p.add_argument("--owner-accepts")
            p.add_argument("--file")
        else:
            p.add_argument("--base", required=True)
            p.add_argument("--head", required=True)
        a = p.parse_args(argv[1:])
        handler = record_main if argv[0] == "record" else floor_main
    else:
        p = argparse.ArgumentParser(prog="plan.py")
        p.add_argument("--pr")
        p.add_argument("--depth")
        p.add_argument("--owner")
        p.add_argument("--reason")
        p.add_argument("--raise", dest="raise_", action="append", default=[])
        p.add_argument("--json", action="store_true")
        a = p.parse_args(argv)
        handler = preview_main
    if getattr(a, "pr", None) is not None and not re.fullmatch(r"[0-9]+", a.pr):
        p.error("--pr is a PR number")
    try:
        return handler(a)
    except Refused as exc:
        print(f"plan.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
