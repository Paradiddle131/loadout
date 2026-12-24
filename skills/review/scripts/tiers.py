#!/usr/bin/env python3
"""The review tier of a change's paths, and the REVIEW.md parser. tier.sh runs it; plan.py imports it.

  tiers.py [--base <ref>] [--head <ref>]   prints the tier, then the paths that decided it.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import subprocess
import sys

# Matched at any depth and in any case; the .md ones are read for `@path` imports.
FLOOR_NAMES = ["CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", "REVIEW.md", "RULES.md", "SKILL.md",
               ".mcp.json", "CODEOWNERS"]
INSTRUCTION = {n.lower() for n in FLOOR_NAMES if n.endswith(".md")}
FLOOR = ["**/.claude/**", "**/.githooks/**", "**/.husky/**", "**/hooks/**", "**/githooks/**",
         ".github/workflows/**", ".github/actions/**", "docs/agents/**", "docs/guardrail-checks.md"]
DEFAULT_ROUTINE = ["*.md", "*.txt", "LICENSE*", "LICENCE*", "COPYING*"]
RANK = {"routine": 0, "standard": 1, "sensitive": 2}
DEPTHS = ("none", "single", "light", "focused", "full")


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def default_base() -> str:
    for ref in ("refs/remotes/origin/HEAD", "origin/main", "origin/master"):
        done = subprocess.run(["git", "rev-parse", "--abbrev-ref", "-q", "--verify", ref], capture_output=True,
                              text=True)
        if done.returncode == 0:
            return done.stdout.strip()
    sys.exit("tier.sh: cannot tell the default branch: pass --base")


def glob_re(g: str, icase: bool = False) -> re.Pattern[str]:
    if "/" not in g.rstrip("/"):
        g = "**/" + g
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif g.startswith("**", i):
            out, i = out + ".*", i + 2
        elif g[i] in "*?":
            out, i = out + ("[^/]*" if g[i] == "*" else "[^/]"), i + 1
        else:
            out, i = out + re.escape(g[i]), i + 1
    return re.compile(out + "$", re.IGNORECASE if icase else 0)


IMPORT = re.compile(r"(?:^|(?<=\s))@([^\s`'\"()<>\[\]{}]+)")


def imports(base: str) -> set[str]:
    """Every file the base's instruction files import with `@path`, followed five levels, as Claude Code does."""
    tree = set(git("ls-tree", "-r", "--name-only", base).splitlines())
    todo = [(f, 0) for f in tree if f.rsplit("/", 1)[-1].lower() in INSTRUCTION]
    seen = {f for f, _ in todo}
    found: set[str] = set()
    while todo:
        path, depth = todo.pop()
        if depth >= 5:
            continue
        text = subprocess.run(["git", "show", f"{base}:{path}"], capture_output=True, text=True).stdout
        text = re.sub(r"`[^`\n]*`", "", re.sub(r"(?ms)^(```|~~~).*?^\1", "", text))  # code imports nothing
        for m in IMPORT.finditer(text):
            ref = m.group(1).rstrip(".,;:!?")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), ref))
            if ref.startswith(("/", "~")) or target not in tree or target in seen:
                continue
            seen.add(target)
            found.add(target)
            todo.append((target, depth + 1))
    return found


class Unparsable(Exception):
    pass


def parse(text: str) -> dict:
    """{'sensitive': [(glob, lenses)], 'routine': [glob] or None, 'depth': <d> or None}."""
    rules: dict = {"sensitive": [], "routine": None, "depth": None}
    section, seen = None, set()
    for n, line in enumerate(text.splitlines(), 1):
        if h := re.match(r"^(#{1,6})\s+(.*?)\s*$", line):
            name = h.group(2).lower()
            section = name if h.group(1) == "##" and name in ("sensitive", "routine") else None
            if section and section in seen:
                raise Unparsable(f"line {n}: a second `## {h.group(2)}`")
            seen.add(section)
            if section == "routine":
                rules["routine"] = []
            continue
        if section is None:
            if d := re.match(r"^Depth:\s*(\S*)\s*$", line):
                if d.group(1) not in DEPTHS:
                    raise Unparsable(f"line {n}: `Depth:` is one of {', '.join(DEPTHS)}")
                rules["depth"] = d.group(1)
            continue
        if not line.strip():
            continue
        item = re.match(r"^\s*[-*]\s+(.*)$", line)
        if not item:
            raise Unparsable(f"line {n}: under `## {section.title()}` every line is a `- ` item")
        body, _, clause = item.group(1).partition(";")
        lenses: list[str] = []
        if clause:
            m = re.fullmatch(r"\s*lenses:\s*([\w-]+(?:\s*,\s*[\w-]+)*)\s*", clause)
            if not m or section != "sensitive":
                raise Unparsable(f"line {n}: the only clause is `; lenses: a, b`, on a sensitive item")
            lenses = [x.strip() for x in m.group(1).split(",")]
        globs_part = body.split(" — ", 1)[0]
        globs = re.findall(r"`([^`]+)`", globs_part)
        if not globs or re.sub(r"`[^`]+`", "", globs_part).strip(" ,"):
            raise Unparsable(f"line {n}: an item is backticked globs, then optionally ` — <reason>`, then "
                             "optionally `; lenses: a, b`")
        if section == "sensitive":
            rules["sensitive"] += [(g, lenses) for g in globs]
        else:
            rules["routine"] += globs
    return rules


def changed(base: str, head: str) -> tuple[str, list[str]]:
    """(merge-base, the paths changed since it; a rename lists both)."""
    mb = git("merge-base", base, head).strip()
    return mb, [x for x in git("diff", "--name-only", "--no-renames", mb, head).splitlines() if x]


def load_rules(base: str) -> tuple[dict, bool]:
    """(rules, broken): REVIEW.md at `base`. An unparsable one warns and makes every path sensitive."""
    shown = subprocess.run(["git", "show", f"{base}:REVIEW.md"], capture_output=True, text=True)
    if shown.returncode:
        return parse(""), False
    try:
        return parse(shown.stdout), False
    except Unparsable as exc:
        print(f"warning: REVIEW.md on {base} cannot be parsed ({exc}): every path counts as sensitive",
              file=sys.stderr)
        return parse(""), True


def rate(paths: list[str], rules: dict, broken: bool, imported: set[str]) -> dict[str, dict]:
    """{path: {'tier', 'lenses'}}: lenses are those REVIEW.md names for the path."""
    floor = [glob_re(g, icase=True) for g in FLOOR_NAMES] + [glob_re(g) for g in FLOOR]
    sensitive = [(glob_re(g), lenses) for g, lenses in rules["sensitive"]]
    routine = [glob_re(g) for g in (rules["routine"] if rules["routine"] is not None else DEFAULT_ROUTINE)]
    out = {}
    for path in paths:
        hits = [lenses for r, lenses in sensitive if r.match(path)]
        if broken or hits or path in imported or any(r.match(path) for r in floor):
            tier = "sensitive"
        elif any(r.match(path) for r in routine):
            tier = "routine"
        else:
            tier = "standard"
        out[path] = {"tier": tier, "lenses": sorted({x for h in hits for x in h})}
    return out


def top_tier(rated: dict[str, dict]) -> str:
    return max((r["tier"] for r in rated.values()), key=RANK.__getitem__)


def main() -> None:
    p = argparse.ArgumentParser(prog="tier.sh")
    p.add_argument("--base")
    p.add_argument("--head", default="HEAD")
    a = p.parse_args()
    base = a.base or default_base()
    try:
        _, paths = changed(base, a.head)
        if not paths:
            print(f"tier.sh: {a.head} changes nothing against {base}", file=sys.stderr)
            sys.exit(2)
        rules, broken = load_rules(base)
        rated = rate(paths, rules, broken, imports(base))
    except RuntimeError as exc:
        sys.exit(f"tier.sh: {exc}")
    top = top_tier(rated)
    print(top)
    for path, r in rated.items():
        if r["tier"] == top:
            print(f"{path} (lenses: {', '.join(r['lenses'])})" if r["lenses"] else path)


if __name__ == "__main__":
    main()
