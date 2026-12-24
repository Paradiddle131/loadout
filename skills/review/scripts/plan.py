#!/usr/bin/env python3
"""Plans a review round: its depth and the agents that run.

  plan.py [--pr <n>] [--depth <d>] [--reason "<why>"] [--raise <reason>]... [--json]
  plan.py floor --base <ref> --head <ref>    what the merge guard runs: `<tier> <floor>`, then `kept <lenses>`

It reads only what GitHub names (the PR's head, the default branch's tip, the PR's review records) and REVIEW.md
from that tip, never from the change. verdict.sh computes the same plan and refuses a round that does not cover it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tiers  # noqa: E402

COR, CLM, GRD, CTL, LEAK, TRIM = ("correctness-reviewer", "claims-auditor", "guardrail-reviewer", "control-prober",
                                  "leak-hunter", "scope-trimmer")
VERIFIER = "finding-verifier"
GENERAL = "general-reviewer"  # depth single: it stands in for the lenses and the verifier
EFFORT = "low"
LENSES = [COR, CLM, GRD, CTL, LEAK, TRIM]
PREFIX = {"COR": COR, "CLM": CLM, "GRD": GRD, "CTL": CTL, "LEAK": LEAK, "TRIM": TRIM, "GEN": GENERAL}
TIER_SET = {"routine": {CLM}, "standard": {COR}, "sensitive": {COR, GRD}}
RAISES = {"personal-data": LEAK, "access": GRD, "spend": GRD, "guardrail": GRD, "guardrail-check": CTL,
          "security": CTL, "scorer": CTL, "question-set": CTL, "scope": TRIM}
DEPTHS = tiers.DEPTHS
DRANK = {d: i for i, d in enumerate(DEPTHS)}
TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
MARKER = re.compile(r"<!-- loadout:(gates|review)((?: [a-z]+=[^\s=]+)+) -->")
SHA = re.compile(r"[0-9a-f]{40}")
RAW = re.compile(r"<details><summary>Verifier output</summary>\n\n(`{3,})text\n(.*?)\n\1\n", re.S)


class Refused(Exception):
    pass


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
        raise Refused(f"cannot read `{endpoint}` from GitHub: {(done.stderr or done.stdout).strip()[-200:]}")
    return json.loads(done.stdout)


def repo_name() -> str:
    if os.environ.get("REVIEW_REPO"):
        return os.environ["REVIEW_REPO"]
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/*$", run("git", "remote", "get-url", "origin").stdout.strip())
    if not m:
        raise Refused("no origin remote: set REVIEW_REPO=owner/name")
    return m.group(1)


def comments(repo: str, pr: str) -> list[dict]:
    """Every comment on the PR, paged by hand: some proxies refuse `--paginate`."""
    out: list[dict] = []
    for page in range(1, 31):
        got = gh(f"repos/{repo}/issues/{pr}/comments?per_page=100&page={page}")
        out += got if isinstance(got, list) else []
        if not isinstance(got, list) or len(got) < 100:
            break
    return sorted(out, key=lambda c: (str(c.get("created_at")), c.get("id") or 0))


def marker(c: dict) -> tuple[str, dict] | None:
    """(kind, fields) of a trusted record's marker line; None for anything else."""
    lines = (c.get("body") or "").replace("\r\n", "\n").split("\n")
    m = MARKER.fullmatch(lines[1].strip()) if len(lines) > 1 else None
    if not m or c.get("author_association") not in TRUSTED:
        return None
    return m.group(1), dict(kv.split("=", 1) for kv in m.group(2).split())


class Change:
    """A change's paths, rated against REVIEW.md at `base`."""

    def __init__(self, base: str, head: str) -> None:
        try:
            self.mb, self.paths = tiers.changed(base, head)
            if not self.paths:
                raise Refused(f"{head} changes nothing against {base}")
            self.rules, self.broken = tiers.load_rules(base)
            self.rated = tiers.rate(self.paths, self.rules, self.broken, tiers.imports(base))
        except RuntimeError as exc:
            raise Refused(str(exc)) from None
        self.head, self.tier = head, tiers.top_tier(self.rated)
        self.floor = max((self.depth_of(p) for p in self.paths), key=DRANK.__getitem__)

    def depth_of(self, path: str) -> str:
        tier, default = self.rated[path]["tier"], self.rules["depth"]
        if tier == "routine":
            return "none"
        if tier == "standard":
            return default or "light"
        return max("focused", default or "focused", key=DRANK.__getitem__)

    def tier_of(self, paths: list[str]) -> str:
        return max((self.rated[p]["tier"] for p in paths), key=tiers.RANK.__getitem__)

    def named(self, paths: list[str]) -> set[str]:
        return {x for p in paths for x in self.rated[p]["lenses"]}

    def kept(self) -> set[str]:
        """What a depth set below the floor still runs: on sensitive paths, guardrail-reviewer and named lenses."""
        sensitive = [p for p in self.paths if self.rated[p]["tier"] == "sensitive"]
        return ({GRD} | self.named(sensitive)) if sensitive else set()

    def tier_set(self, paths: list[str]) -> set[str]:
        top = self.tier_of(paths)
        return TIER_SET[top] | (self.named(paths) if top == "sensitive" else set())


def prior_round(records: list[dict], change: Change) -> tuple[str, str, set[str]] | None:
    """(reviewed commit, depth, lenses its must-fix ids came from) of the newest review record a fix round can
    follow: unedited, at the change's tier or above, for an earlier commit of this change."""
    reviews = [c for c in records if (marker(c) or ("",))[0] == "review"]
    if not reviews:
        return None
    c = reviews[-1]
    f = marker(c)[1]
    raw = RAW.search((c.get("body") or "").replace("\r\n", "\n"))
    reviewed = f.get("reviewed", "")
    if (c.get("updated_at") != c.get("created_at") or not raw or not SHA.fullmatch(reviewed)
            or tiers.RANK.get(f.get("tier", ""), -1) < tiers.RANK[change.tier] or f.get("depth") not in DRANK
            or run("git", "cat-file", "-e", f"{reviewed}^{{commit}}").returncode or reviewed == change.head
            or not is_ancestor(reviewed, change.head) or is_ancestor(reviewed, change.mb)):
        return None
    try:
        blocking = read_output(raw.group(2))[2]
    except Refused:
        return None
    prefixes = {i.split("-", 1)[0] for b in blocking for i in re.split(r"[,\s]+", b["ids"]) if i}
    return reviewed, f["depth"], {PREFIX.get(p, COR) for p in prefixes}


def read_output(text: str) -> tuple[str, str, list[dict]]:
    """(verdict, reviewed sha, blocking items) from the verifier output's header: its first three non-blank lines
    `VERDICT:`, `Reviewed:`, `Blocking:`. Any other line shaped like them refuses, so no decoy can decide it."""
    lines = [ln.strip() for ln in text.split("\n")]
    keys = ("VERDICT:", "Reviewed:", "Blocking:")
    header = [ln for ln in lines if ln][:3]
    if [h.split(" ", 1)[0] for h in header] != list(keys):
        raise Refused("the verifier output must open with `VERDICT:`, `Reviewed:` and `Blocking:` lines")
    if sum(ln.startswith(keys) for ln in lines) != 3:
        raise Refused("the verifier output holds a second `VERDICT:`, `Reviewed:` or `Blocking:` line")
    verdict = header[0].split(":", 1)[1].strip()
    reviewed = header[1].split(":", 1)[1].strip(" `")
    block = header[2].split(":", 1)[1].strip()
    if verdict not in ("PASS", "FAIL") or not re.fullmatch(r"[0-9a-f]{7,40}", reviewed):
        raise Refused("`VERDICT:` is PASS or FAIL, and `Reviewed:` a commit sha")
    try:
        items = [] if block == "none" else json.loads(block)
    except ValueError:
        raise Refused("`Blocking:` is `none` or a JSON list of {\"ids\", \"harm\"}") from None
    if not isinstance(items, list) or not all(isinstance(b, dict) and str(b.get("ids", "")).strip()
                                              and len(str(b.get("harm", "")).split()) >= 2 for b in items):
        raise Refused("each `Blocking:` item names its ids and a harm of two words or more")
    if (verdict == "PASS") != (not items):
        raise Refused("a PASS lists no blocking finding, and a FAIL lists at least one")
    for b in items:
        for i in re.split(r"[,\s]+", str(b["ids"])):
            if i and not re.search(rf"^###\s[^\n]*(?<![\w-]){re.escape(i)}(?![\w-])", text, re.M):
                raise Refused(f"`Blocking:` lists {i}, which no `### {i}` block below holds")
    return verdict, reviewed, items


def checked_reason(reason: str | None) -> str | None:
    if reason is not None and (len(reason.split()) < 4 or len(reason) > 300 or "\n" in reason or "-->" in reason):
        raise Refused("--reason is one line of 4 to 300 characters' worth of words: what the change touches and "
                      "why the depth covers its risk")
    return reason


def make_plan(change: Change, prior: tuple[str, str, set[str]] | None, first: bool, want: str | None = None,
              reason: str | None = None, raises: list[str] | None = None) -> dict:
    """The round's plan. `first`: the PR has no review record yet. A `want` with a `reason` sets the depth exactly,
    below the floor too; light keeps the lenses Change.kept names, and single is refused where REVIEW.md names one."""
    if want is not None and want not in DEPTHS:
        raise Refused(f"--depth is one of {', '.join(DEPTHS)}")
    if reason is not None and want is None:
        raise Refused("--reason goes with the --depth it explains")
    reason = checked_reason(reason)
    if unknown := [r for r in raises or [] if r not in RAISES]:
        raise Refused(f"--raise {unknown[0]!r} is not one of {', '.join(RAISES)}")
    raised = {RAISES[r] for r in raises or []}
    floor = max(change.floor, "light", key=DRANK.__getitem__) if raised else change.floor
    if want is not None and reason is None and DRANK[want] < DRANK[floor]:
        raise Refused(f"--depth {want} is below the floor, {floor}: give --reason to set it lower")
    depth = want if reason is not None else max(floor, want or "none", key=DRANK.__getitem__)
    below = DRANK[depth] < DRANK[floor]
    kept = change.kept() if below else set()
    if depth == "single" and change.broken:
        raise Refused("--depth single needs a REVIEW.md that parses: set light or deeper")
    if depth == "single" and (need := change.named(change.paths) | raised):
        raise Refused(f"--depth single would drop {', '.join(sorted(need))}, which REVIEW.md or a raise names: "
                      "set light or deeper")
    if depth == "none" and (kept or raised):
        raise Refused(f"--depth none would drop {', '.join(sorted(kept | raised))}, which the paths or a raise "
                      "keep: set light or deeper")
    if prior and DRANK[prior[1]] < DRANK[depth]:
        prior = None
    fix = [p for p in git("diff", "--name-only", "--no-renames", prior[0], change.head).splitlines()
           if p in change.rated] if prior else []
    if depth == "none":
        lenses: set[str] = set()
    elif depth == "single":
        lenses, kept = {GENERAL}, set()
    elif depth == "light":
        lenses = set() if raised and change.tier == "routine" else {CLM} if change.tier == "routine" else {COR}
    elif not fix or depth == "full":
        lenses = change.tier_set(change.paths) | ({TRIM} if first else set())
    else:
        # control-prober reads a named path once: a later round runs it for its own must-fix, or by a raise
        seen = git("diff", "--name-only", "--no-renames", f"{change.mb}...{prior[0]}").splitlines()
        lenses = (prior[2] - {GENERAL}) | (change.named(fix) - {CTL}) | (change.named([p for p in fix if p not in seen]) & {CTL})
        if change.tier_of(fix) != "routine":
            lenses.add(COR)
        if change.tier_of(fix) == "sensitive":
            lenses |= TIER_SET["sensitive"]
        lenses = lenses or {CLM}
    lenses |= raised | kept
    order = sorted(lenses, key=lambda x: (LENSES.index(x) if x in LENSES else len(LENSES), x))
    agents = [*order, VERIFIER] if order and depth != "single" else order
    size = git("diff", "--shortstat", "--no-renames", change.mb, change.head)
    return {"tier": change.tier, "floor": change.floor, "depth": depth, "set": reason is not None,
            "reason": reason, "raise": sorted(raises or []), "since": prior[0] if fix else None,
            "lenses": order, "agents": agents, "effort": EFFORT, "size": size}


def from_github(pr: str | None, want: str | None = None, reason: str | None = None,
                raises: list[str] | None = None) -> tuple[dict, dict, list[dict]]:
    """(plan, PR, its trusted records) for a PR, read from GitHub and fetched by the shas it names."""
    repo = repo_name()
    if pr is None:
        branch = run("git", "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
        got = gh(f"repos/{repo}/pulls?head={repo.split('/')[0]}:{branch}&state=open&per_page=1") if branch else []
        if not got:
            raise Refused("no open PR for this branch: pass --pr <n>")
        pr = str(got[0]["number"])
    info = gh(f"repos/{repo}/pulls/{pr}")
    head, base = info["head"]["sha"], info["base"]["repo"]["default_branch"]
    tip = gh(f"repos/{repo}/branches/{base}")["commit"]["sha"]
    git("fetch", "-q", "--force", "origin", f"+refs/heads/{base}:refs/remotes/origin/{base}")
    if run("git", "cat-file", "-e", f"{tip}^{{commit}}").returncode:
        raise Refused(f"the fetched {base} does not hold GitHub's tip {tip}")
    if run("git", "cat-file", "-e", f"{head}^{{commit}}").returncode:
        raise Refused(f"this clone does not hold the PR's head {head}: fetch it")
    records = [c for c in comments(repo, pr) if marker(c)]
    change = Change(tip, head)
    first = not any(marker(c)[0] == "review" for c in records)
    plan = make_plan(change, prior_round(records, change), first, want, reason, raises)
    return {**plan, "pr": pr, "head": head, "base": base, "tip": tip, "repo": repo}, info, records


def show(plan: dict) -> str:
    lines = [f"size: {plan['size']}", f"tier: {plan['tier']} (floor {plan['floor']})",
             f"depth: {plan['depth']}" + (f", set: {plan['reason']}" if plan["set"] else ""),
             "round: " + (f"fix, since {plan['since']}" if plan["since"] else "whole change")]
    lines.append(f"agents, on {plan['effort']} effort: " + (", ".join(plan["agents"]) or "none"))
    return "\n".join(lines)


def kit_update() -> tuple[bool, str]:
    """(updated, warning) for the kit's own clone: a long session keeps the kit it started with.
    On main with a clean tree it fast-forwards to the remote main; elsewhere it only warns.
    Silent when current, offline or not the kit's clone (its top holds this skills folder and a plugin manifest)."""
    here = Path(__file__).resolve().parent

    def call(*a: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(here), *a], capture_output=True, text=True, timeout=15)

    try:
        top = call("rev-parse", "--show-toplevel").stdout.strip()
        if not top or Path(top).resolve() != here.parents[2] or not Path(top, ".claude-plugin").is_dir():
            return False, ""
        tip = call("ls-remote", "origin", "refs/heads/main").stdout.split("\t")[0]
        if not tip or not call("merge-base", "--is-ancestor", tip, "HEAD").returncode:
            return False, ""
        if (call("symbolic-ref", "--short", "-q", "HEAD").stdout.strip() == "main"
                and not call("status", "--porcelain", "--untracked-files=no").stdout.strip()
                and not os.environ.get("REVIEW_KIT_UPDATED")
                and not call("fetch", "-q", "origin", "refs/heads/main").returncode
                and not call("merge", "-q", "--ff-only", tip).returncode):
            return True, ""
    except (OSError, subprocess.SubprocessError):
        return False, ""
    return False, f"warning: this review kit lacks commits on its main and could not update itself: pull {top}"


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["floor"]:
            p = argparse.ArgumentParser(prog="plan.py floor")
            p.add_argument("floor")
            p.add_argument("--base", required=True)
            p.add_argument("--head", required=True)
            a = p.parse_args(argv)
            change = Change(a.base, a.head)
            print(f"{change.tier} {change.floor}\nkept {','.join(sorted(change.kept())) or 'none'}")
            return 0
        p = argparse.ArgumentParser(prog="plan.py")
        p.add_argument("--pr")
        p.add_argument("--depth")
        p.add_argument("--reason")
        p.add_argument("--raise", dest="raises", action="append")
        p.add_argument("--json", action="store_true")
        a = p.parse_args(argv)
        updated, warning = kit_update()
        if updated:
            print("plan.py: the review kit moved to its main; re-read the review skill", file=sys.stderr)
            os.environ["REVIEW_KIT_UPDATED"] = "1"  # one re-run at most
            os.execv(sys.executable, [sys.executable, __file__, *argv])
        if warning:
            print(warning, file=sys.stderr)
        plan = from_github(a.pr, a.depth, a.reason, a.raises)[0]
        print(json.dumps(plan, indent=2) if a.json else show(plan))
        return 0
    except Refused as exc:
        print(f"plan.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
