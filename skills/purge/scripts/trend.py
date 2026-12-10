#!/usr/bin/env python3
"""Measures what a purge cuts at every commit on the default branch, and flags any measure growing too fast.

  trend.py [--repo DIR]... [--json FILE] [--html FILE] [--prs] [--allow NAME=PCT]...

A purge is a commit that cuts 5% or more of any measure. Prints each measure now, its low since the
last purge (else in the last two weeks), and its growth since that low against --allow (percent per
week, counted over at least a week). Status: ok within the allowance, amber
within twice it, red beyond; exits 1 on any red. --prs adds review rounds, must-fix findings and gate
seconds per merged PR from the review skill's records (needs gh). --json keeps the series and is
the cache for the next run. --html writes the one-page view from trend.html beside this script.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import time
import tokenize
from datetime import datetime
from pathlib import Path
from statistics import median

ALLOW = {"tests": 5, "test_lines": 5, "code_lines": 10, "comment_words": 5, "doc_words": 5,
         "rules_words": 3, "checks": 5, "gate_seconds": 10, "review_rounds": 2.0, "must_fix": 2.0}
CEILINGS = {"review_rounds", "must_fix"}  # a mean over the last ten reviewed PRs, not a growth rate
WEEK = 7 * 86400
COMMENT = {".py": "#", ".sh": "#", ".bash": "#", ".rb": "#", ".sql": "--", ".js": "//", ".cjs": "//",
           ".mjs": "//", ".ts": "//", ".tsx": "//", ".go": "//", ".rs": "//", ".java": "//"}
TEST = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*$|[._]test\.\w+$")
RULES = re.compile(r"(^|/)(skills|agents|ways|\.claude|docs/agents)/|(^|/)(AGENTS|CLAUDE|RULES|REVIEW|SKILL)\.md$")
TEST_DEF = re.compile(r"^\s*(async\s+)?def test_|^\s*(it|test)\(", re.M)
TARGET = re.compile(r"^[A-Za-z0-9_.-]+:(?!=)", re.M)


def sh(*cmd: str, cwd: str = ".") -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout


def words(text: str) -> int:
    return len(text.split())


def measure(path: str, text: str) -> dict[str, int]:
    """One file's share of each measure."""
    name, ext = path.rsplit("/", 1)[-1], Path(path).suffix
    if ext == ".md":
        return {"rules_words" if RULES.search(path) else "doc_words": words(text)}
    m = {"checks": len(TARGET.findall(text)) - text.count(".PHONY:")} if name == "Makefile" else {}
    prefix = COMMENT.get(ext)
    if not prefix:
        return m
    lines = text.splitlines()
    prose: set[int] = set()  # comment and docstring line numbers, from 1
    said = 0
    if ext == ".py":
        try:
            for tok in tokenize.generate_tokens(io.StringIO(text).readline):
                if tok.type == tokenize.COMMENT and not tok.string.startswith("#!"):
                    said += words(tok.string.lstrip("#"))
                    if not lines[tok.start[0] - 1][: tok.start[1]].strip():
                        prose.add(tok.start[0])
            for node in ast.walk(ast.parse(text)):
                body = getattr(node, "body", None)
                if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                        and isinstance(getattr(body[0], "value", None), ast.Constant) \
                        and isinstance(body[0].value.value, str):
                    said += words(body[0].value.value)
                    prose.update(range(body[0].lineno, body[0].end_lineno + 1))
        except (SyntaxError, tokenize.TokenError, ValueError):
            pass
    else:
        for i, line in enumerate(lines, 1):
            if line.strip().startswith(prefix) and not line.startswith("#!"):
                said += words(line.strip()[len(prefix):])
                prose.add(i)
    code = sum(1 for i, line in enumerate(lines, 1) if line.strip() and i not in prose)
    test = bool(TEST.search(path))
    m |= {"comment_words": said, "test_lines" if test else "code_lines": code}
    if test:
        m["tests"] = len(TEST_DEF.findall(text))
    elif name.startswith(("check-", "check_")):
        m["checks"] = m.get("checks", 0) + 1
    return m


def default_ref(repo: str) -> str:
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        if subprocess.run(["git", "rev-parse", "-q", "--verify", ref], cwd=repo, capture_output=True).returncode == 0:
            return ref
    return "HEAD"


def commits(repo: str, known: dict[str, dict]) -> list[dict]:
    """One point per first-parent commit; a point already in the cache is kept as it was."""
    log = sh("git", "log", "--first-parent", "--reverse", "--format=%H%x09%ct%x09%s", default_ref(repo), cwd=repo)
    cat = subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    blobs: dict[str, dict[str, int]] = {}
    points = []
    for line in log.splitlines():
        sha, t, subject = line.split("\t", 2)
        if sha[:10] in known:
            points.append(known[sha[:10]])
            continue
        total: dict[str, int] = {}
        for entry in sh("git", "ls-tree", "-r", sha, cwd=repo).splitlines():
            meta, path = entry.split("\t", 1)
            mode, kind, blob = meta.split()
            if kind != "blob" or mode == "120000":
                continue
            if blob not in blobs:
                cat.stdin.write(blob.encode() + b"\n")
                cat.stdin.flush()
                size = int(cat.stdout.readline().split()[2])
                data = cat.stdout.read(size + 1)[:-1]
                blobs[blob] = measure(path, data.decode("utf-8", "replace")) if b"\0" not in data[:8000] else {}
            for k, v in blobs[blob].items():
                total[k] = total.get(k, 0) + v
        points.append({"t": int(t), "sha": sha[:10], "title": subject[:100], "m": total})
    cat.stdin.close()
    return points


def pull_requests(repo: str, known: dict[str, dict]) -> list[dict]:
    """Merged PRs with their review rounds, must-fix findings and last passing gate time."""
    url = sh("git", "remote", "get-url", "origin", cwd=repo).strip()
    slug = re.search(r"[:/]([^/:]+/[^/]+?)(\.git)?/?$", url).group(1)
    out, page = [], 1
    while True:
        got = json.loads(sh("gh", "api", f"repos/{slug}/pulls?state=closed&per_page=100&page={page}", cwd=repo))
        out += [p for p in got if p["merged_at"]]
        if len(got) < 100:
            break
        page += 1
    prs = []
    for p in sorted(out, key=lambda p: p["merged_at"]):
        if str(p["number"]) in known:
            prs.append(known[str(p["number"])])
            continue
        bodies = [c["body"] for c in json.loads(sh("gh", "api", f"repos/{slug}/issues/{p['number']}/comments?per_page=100", cwd=repo))]
        reviews = [b for b in bodies if "<!-- loadout:review " in b]
        fixes = sum(len(re.findall(r"^### ", b.split("## Must-fix", 1)[1].split("\n## ", 1)[0], re.M))
                    for b in reviews if "## Must-fix" in b)
        # A record that sums up earlier rounds lists their must-fix as "Round 1 (sha) FAIL: a, b, c."
        fixes = fixes or sum(len(re.split(r"[,;]", m)) for b in reviews
                             for m in re.findall(r"Round \d+\b[^.\n]*?FAIL: ([^.\n]+)", b))
        gates = [int(m) for b in bodies if "Gates: success" in b.split("\n", 1)[0]
                 for m in re.findall(r"after (\d+) s", b)]
        t = int(datetime.fromisoformat(p["merged_at"].replace("Z", "+00:00")).timestamp())
        failed = [int(n) for b in reviews for n in re.findall(r"Round (\d+)\b[^.\n]*?FAIL", b)]
        prs.append({"n": p["number"], "t": t, "title": p["title"][:100],
                    "rounds": max(len(reviews), max(failed, default=0) + bool(failed)),
                    "must_fix": fixes, "gate_seconds": gates[-1] if gates else None})
    return prs


def series(points: list[dict], prs: list[dict]) -> dict[str, list[list]]:
    """Each measure as [time, value, label] rows; PR measures as rolling values over recent PRs."""
    out: dict[str, list[list]] = {}
    for k in ALLOW:
        if k in ("review_rounds", "must_fix", "gate_seconds"):
            continue
        rows = [[p["t"], p["m"].get(k, 0), f"{p['sha'][:7]} {p['title']}"] for p in points]
        if any(r[1] for r in rows):
            out[k] = rows
    reviewed = [p for p in prs if p["rounds"]]
    for k, field, pool, roll in (("review_rounds", "rounds", reviewed, 10), ("must_fix", "must_fix", reviewed, 10),
                                 ("gate_seconds", "gate_seconds", [p for p in prs if p["gate_seconds"]], 5)):
        rows = []
        for i, p in enumerate(pool):
            recent = [q[field] for q in pool[max(0, i - roll + 1): i + 1]]
            value = median(recent) if k == "gate_seconds" else sum(recent) / len(recent)
            rows.append([p["t"], round(value, 2), f"#{p['n']} {p['title']} ({p[field]})"])
        if rows:
            out[k] = rows
    return out


def purges(points: list[dict]) -> list[list]:
    """[time, label] of each commit that cut 5% or more of any measure."""
    return [[b["t"], f"{b['sha'][:7]} {b['title']}"] for a, b in zip(points, points[1:])
            if any(v and b["m"].get(k, 0) <= 0.95 * v for k, v in a["m"].items())]


def status(rows: list[list], name: str, allow: float, since: int) -> dict:
    now, cur = rows[-1][0], rows[-1][1]
    if name in CEILINGS:
        level = "ok" if cur <= allow else "amber" if cur <= 1.5 * allow else "red"
        return {"now": cur, "allow": allow, "status": level}
    recent = [r for r in rows if r[0] >= since] or rows[-1:]
    low = min(recent, key=lambda r: (r[1], r[0]))
    grown = (cur - low[1]) / low[1] * 100 if low[1] else 0.0
    budget = allow * max(now - low[0], WEEK) / WEEK
    level = "ok" if grown <= budget else "amber" if grown <= 2 * budget else "red"
    return {"now": cur, "low": low[:2], "grown": round(grown, 1), "budget": round(budget, 1),
            "allow": allow, "status": level}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--json", type=Path)
    ap.add_argument("--html", type=Path)
    ap.add_argument("--prs", action="store_true")
    ap.add_argument("--allow", action="append", default=[], metavar="NAME=PCT")
    a = ap.parse_args()
    allow = ALLOW | {k: float(v) for k, v in (s.split("=", 1) for s in a.allow)}
    cache = json.loads(a.json.read_text()) if a.json and a.json.exists() else {"repos": {}}
    worst = 0
    for repo in a.repo or ["."]:
        name = Path(sh("git", "rev-parse", "--show-toplevel", cwd=repo).strip()).name
        old = cache["repos"].get(name, {})
        points = commits(repo, {p["sha"]: p for p in old.get("points", [])})
        prs = pull_requests(repo, {str(p["n"]): p for p in old.get("prs", [])}) if a.prs else old.get("prs", [])
        rows = series(points, prs)
        cuts = purges(points)
        since = cuts[-1][0] if cuts else points[-1]["t"] - 2 * WEEK
        st = {k: status(v, k, allow[k], since) for k, v in rows.items()}
        cache["repos"][name] = {"points": points, "prs": prs, "series": rows, "status": st, "purges": cuts, "since": since}
        print(f"{name} @ {points[-1]['sha'][:7]}, since {datetime.fromtimestamp(since):%Y-%m-%d %H:%M}")
        for k, s in st.items():
            worst = max(worst, ["ok", "amber", "red"].index(s["status"]))
            if k in CEILINGS:
                print(f"  {s['status']:<6}{k:<15}{s['now']:>10,} (ceiling {s['allow']})")
            else:
                print(f"  {s['status']:<6}{k:<15}{s['now']:>10,}  low {s['low'][1]:,}  "
                      f"{s['grown']:+.1f}% (allowed {s['budget']:+.1f}%)")
    cache["generated"] = int(time.time())
    if a.json:
        a.json.write_text(json.dumps(cache, separators=(",", ":")))
    if a.html:
        view = {"generated": cache["generated"], "repos": {
            n: {k: r[k] for k in ("series", "status", "purges", "since")} for n, r in cache["repos"].items()}}
        page = Path(__file__).with_name("trend.html").read_text()
        a.html.write_text(page.replace("/*DATA*/null", json.dumps(view, separators=(",", ":"))))
    return 1 if worst == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
