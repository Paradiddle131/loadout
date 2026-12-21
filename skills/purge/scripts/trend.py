#!/usr/bin/env python3
"""Measures what a purge cuts at each first-parent commit of the default branch, and flags fast regrowth.

  trend.py [--repo DIR]... [--json FILE] [--html FILE] [--prs] [--allow NAME=PCT]...

A purge is a commit that cuts 5% or more of a measure. Prints each measure now, its low since the day of its
own last purge (else in the last 14 days with a commit), and its growth since that low against --allow: a fixed
limit for prose, ratios and gate time, which should hold their level; a pace in percent per week of work (seven days with a
commit, at least one week, at least one unit a week) for machinery that should grow slowly; a ceiling for review
means. Idle days earn no allowance. Sizes that grow with the product are shown without a status. Status: ok
within the allowance, amber within twice it or when a limit would be crossed at the last week of work's growth,
red beyond; exits 1 on any red. --prs adds review rounds, must-fix findings and gate
CPU seconds per merged PR from the review skill's records, and their weekly roll-up (needs gh). --json keeps the
series, and its PRs are not fetched again until VERSION changes. --html writes the one-page view from trend.html
beside this script.
"""

from __future__ import annotations

import argparse
import ast
import importlib.machinery
import importlib.util
import io
import json
import re
import subprocess
import sys
import time
import tokenize
from collections import Counter
from datetime import datetime
from functools import cache
from pathlib import Path
from statistics import median

VERSION = 8  # of the measures' definitions: raise it with any change to what they count (the page shows it)
ALLOW = {"doc_words": 10, "rules_words": 10, "test_ratio": 5, "comment_density": 20, "over_comment_budget": 0, "checks": 5,
         "copied_lines": 5, "gate_cpu": 50, "review_rounds": 2.0, "must_fix": 2.0}
SHOWN = ("tests", "test_lines", "code_lines", "targets")  # they grow with the product: a status would flag feature work
# Growth since the low, whatever the time: a pace compounds, so prose under one would quadruple in a year
# Gate time too, and a wide one: the same gate on the same commit costs a quarter more CPU on a slower machine
LIMITS = {"doc_words", "rules_words", "test_ratio", "comment_density", "over_comment_budget", "gate_cpu"}
PER_PR = ("review_rounds", "must_fix", "gate_cpu")  # read from PR records; the rest are counted in the tree
CEILINGS = {"review_rounds", "must_fix"}  # a mean over the last ten reviewed PRs, not a growth rate
DAY = 86400
WEEK = 7 * DAY
COMMENT = {".py": "#", ".sh": "#", ".bash": "#", ".rb": "#", ".sql": "--", ".js": "//", ".cjs": "//",
           ".mjs": "//", ".ts": "//", ".tsx": "//", ".go": "//", ".rs": "//", ".java": "//"}
TEST = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*$|[._]test\.\w+$")
RULES = re.compile(r"(^|/)(skills|agents|ways|\.claude|docs/agents)/|(^|/)(AGENTS|CLAUDE|RULES|REVIEW|SKILL)\.md$")
DATA = re.compile(r"(^|/)okf/")  # an Open Knowledge Format bundle: records kept as Markdown, read by programs, not prose
TEST_DEF = re.compile(r"^\s*(async\s+)?def test_|^\s*(it|test)\(", re.M)
TARGET = re.compile(r"^([A-Za-z0-9_.-]+):(?!=)(.*)", re.M)
VARIABLE = re.compile(r"^\s*(export\s+)?[A-Za-z_]\w*\s*[:+?!]?=")  # `name: VAR = x` sets a variable, adds no target
STEP = 20  # a commit growing a measure this many percent is marked on the page, as a cut of 5% is


def sh(*cmd: str, cwd: str = ".") -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout


def words(text: str) -> int:
    return len(text.split())


def copied(text: str) -> int:
    """Lines of 40 characters or more past their second copy in one file: a block pasted a third time."""
    seen = Counter(s for line in text.splitlines() if len(s := line.strip()) >= 40)
    return sum(n - 2 for n in seen.values() if n > 2)


def measure(path: str, text: str) -> dict[str, int]:
    """One file's share of each measure."""
    name, ext = path.rsplit("/", 1)[-1], Path(path).suffix
    if ext == ".md":
        return {} if DATA.search(path) else {"rules_words" if RULES.search(path) else "doc_words": words(text)}
    test = bool(TEST.search(path))
    m = makefile(text) if name == "Makefile" else {}
    if name.startswith(("check-", "check_")) and not test:
        m["checks"] = m.get("checks", 0) + 1
    if not ext and text.startswith("#!"):  # a script named without a suffix: its #! line names the language
        ext = ".py" if "python" in text.split("\n", 1)[0] else ".sh"
    prefix = COMMENT.get(ext)
    if (name == "Makefile" or prefix and not test) and (n := copied(text)):
        m["copied_lines"] = n
    if not prefix:
        return m
    lines = text.splitlines()
    prose = {1} if text.startswith("#!") else set()  # comment and docstring line numbers, from 1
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
    m |= {"comment_words": said, "test_lines" if test else "code_lines": code}
    if test:
        m["tests"] = len(TEST_DEF.findall(text))
    return m


def makefile(text: str) -> dict[str, int]:
    """Each target once: what `make check` runs directly are checks, the rest are other targets."""
    found: dict[str, set[str]] = {}
    for target, rest in TARGET.findall(text):
        if not target.startswith(".") and not VARIABLE.match(rest):
            found.setdefault(target, set()).update(rest.split(";")[0].split())
    gate = found.get("check", set()) & found.keys()
    return {"checks": len(gate), "targets": len(found) - len(gate)} if gate else {"targets": len(found)}


def default_ref(repo: str) -> str:
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        if subprocess.run(["git", "rev-parse", "-q", "--verify", ref], cwd=repo, capture_output=True).returncode == 0:
            return ref
    return "HEAD"


def snapshot(repo: str, sha: str, cat: subprocess.Popen, blobs: dict) -> dict[str, int]:
    """Every measure summed over one commit's tree; `cat` is a `git cat-file --batch`, `blobs` its cache."""
    total: dict[str, int] = {}
    files: dict[str, dict[str, int]] = {}
    for entry in sh("git", "ls-tree", "-r", sha, cwd=repo).splitlines():
        meta, path = entry.split("\t", 1)
        mode, kind, blob = meta.split()
        if kind != "blob" or mode == "120000":
            continue
        if (blob, path) not in blobs:
            cat.stdin.write(blob.encode() + b"\n")
            cat.stdin.flush()
            size = int(cat.stdout.readline().split()[2])
            data = cat.stdout.read(size + 1)[:-1]
            text = data.decode("utf-8", "replace")
            blobs[blob, path] = measure(path, text) | {"words": words(text)} if b"\0" not in data[:8000] else {}
            if path == ".word-budgets":
                blobs[blob, path]["budgets"] = text  # type: ignore[assignment]
        files[path] = blobs[blob, path]
        for k, v in blobs[blob, path].items():
            if isinstance(v, int):
                total[k] = total.get(k, 0) + v
    return total | at_budget(files)


def commits(repo: str) -> list[dict]:
    """One point per first-parent commit. A shallow clone is deepened first: its history would start mid-way and hide the purge."""
    if sh("git", "rev-parse", "--is-shallow-repository", cwd=repo).strip() == "true":
        sh("git", "fetch", "--quiet", "--unshallow", cwd=repo)
    log = sh("git", "log", "--first-parent", "--reverse", "--format=%H%x09%ct%x09%s%x09%b%x1e", default_ref(repo), cwd=repo)
    cat = subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    blobs: dict[tuple[str, str], dict[str, int]] = {}
    points = []
    for line in log.split("\x1e")[:-1]:
        sha, t, subject, body = line.strip("\n").split("\t", 3)
        if merged := re.match(r"Merge pull request #(\d+) from ", subject):  # GitHub puts the PR's title in the body
            subject = f"{body.strip().splitlines()[0]} (#{merged[1]})" if body.strip() else subject
        total = snapshot(repo, sha, cat, blobs)
        pr = re.search(r" \(#\d+\)$", subject)  # kept through the cut: the page links the PR from it
        title = subject if len(subject) <= 100 else subject[: 99 - (len(pr[0]) if pr else 0)] + "…" + (pr[0] if pr else "")
        points.append({"t": int(t), "sha": sha[:10], "title": title, "m": total})
    cat.stdin.close()
    return points


def mark(body: str) -> dict | None:
    """A review record's marker, read from its second line as the merge guard reads it, never from quoted text."""
    lines = body.split("\n", 2)
    found = len(lines) > 1 and lines[0].startswith("🤖 Review:") and re.match(r"\s*<!-- loadout:review (.*?)-->", lines[1])
    return dict(kv.split("=", 1) for kv in found.group(1).split() if "=" in kv) if found else None


def reviewed(bodies: list[str]) -> list[tuple[str, dict]]:
    """Each record of a round some reviewer ran; a depth-none record says none ran."""
    return [(b, m) for b in bodies if (m := mark(b)) and m.get("depth") != "none"]


def records(bodies: list[str]) -> dict:
    """Review rounds, must-fix findings and the last passing gate time in one PR's comments."""
    reviews = [b for b, _ in reviewed(bodies)]
    fixes = sum(len(re.findall(r"^### ", b.split("## Must-fix", 1)[1].split("\n## ", 1)[0], re.M))
                for b in reviews if "## Must-fix" in b)
    # A verifier may sum up earlier rounds in its last record as "Round 1 (sha) FAIL: a, b, c."
    summed = [(int(n), items) for b in reviews for n, items in re.findall(r"Round (\d+)\b[^.\n]*?FAIL: ([^.\n]+)", b)]
    fixes = fixes or sum(len(re.split(r"[,;]", items)) for _, items in summed)
    # CPU seconds, not wall time: the same gate's wall time varies by half from one cloud machine to the next
    gates = [(int(m), cmd[0] if (cmd := re.findall(r"^- Command: `(.*)`$", b, re.M)) else "")
             for b in bodies if "Gates: success" in b.split("\n", 1)[0] for m in re.findall(r"(\d+) CPU s", b)]
    return {"rounds": max(len(reviews), max((n + 1 for n, _ in summed), default=0)), "must_fix": fixes,
            "gate_cpu": gates[-1][0] if gates else None, "gate_cmd": gates[-1][1] if gates else None}


def lens_usage(body: str) -> list[list[str]]:
    """[agent, model, effort, tokens, seconds, findings] per lens, from a review record's third line."""
    lines = body.split("\n", 3)
    found = len(lines) > 2 and re.match(r"<!-- loadout:review:round (.*?)-->", lines[2])
    return [x for v in re.findall(r"\blens=(\S+)", found.group(1)) if len(x := v.split(":")) == 6
            and x[3].isdigit() and x[4].isdigit()] if found else []


def review_facts(bodies: list[str], head: str, opened: int, merged: int) -> dict:
    """What the Review tab plots for one PR: a pass on its head, a pass on round one, the heavy tier, time open,
    and the reviewers' tokens and minutes over every round."""
    marks = [m for _, m in reviewed(bodies)]
    passes = [m for b in bodies if (m := mark(b)) and m.get("state") == "success"]
    once = {m.get("reviewed"): b for b, m in reviewed(bodies)}  # a re-record after a clean merge counts once
    usage = [(int(x[3]), int(x[4])) for b in once.values() for x in lens_usage(b)]
    return {"covered": any(m.get("sha") == head for m in passes),
            "first_pass": marks[0].get("state") == "success" if marks else None,
            "sensitive": marks[-1].get("tier") == "sensitive" if marks else None, "open_min": (merged - opened) // 60,
            "tokens": sum(t for t, _ in usage) if usage else None,
            "agent_min": round(sum(s for _, s in usage) / 60) if usage else None}


def weekly(prs: list[dict]) -> list[list]:
    """[week start, PRs, % covered, % passed round one, rounds, must-fix, % sensitive, median minutes open,
    review tokens, reviewer minutes] per week; the last two are means over the PRs whose records carry usage."""
    weeks: dict[int, list[dict]] = {}
    for p in prs:
        if "covered" in p:
            weeks.setdefault(p["t"] - (p["t"] - 4 * 86400) % WEEK, []).append(p)  # weeks start on Monday 00:00 UTC
    out = []
    for t, ps in sorted(weeks.items()):
        rv = [p for p in ps if p["rounds"]]
        share = lambda xs: round(100 * sum(xs) / len(xs)) if xs else None  # noqa: E731
        mean = lambda xs: round(sum(xs) / len(xs), 1) if xs else None  # noqa: E731
        out.append([t, len(ps), share([p["covered"] for p in ps]), share([p["first_pass"] for p in rv]),
                    mean([p["rounds"] for p in rv]), mean([p["must_fix"] for p in rv]),
                    share([p["sensitive"] for p in rv]), median(p["open_min"] for p in ps),
                    mean([p["tokens"] for p in ps if p.get("tokens")]), mean([p["agent_min"] for p in ps if p.get("tokens")])])
    return out


def gh_pages(path: str, repo: str) -> list[dict]:
    out, page = [], 1
    while True:
        got = json.loads(sh("gh", "api", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}", cwd=repo))
        out += got
        if len(got) < 100:
            return out
        page += 1


def slug(repo: str) -> str | None:
    """owner/name of the origin remote, if there is one."""
    done = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo, capture_output=True, text=True)
    found = re.search(r"[:/]([^/:]+/[^/]+?)(\.git)?/?$", done.stdout.strip())
    return found.group(1) if found else None


def pull_requests(repo: str, known: dict[str, dict]) -> list[dict]:
    """Merged PRs with their review records; a PR already in the cache is not fetched again."""
    full = slug(repo)
    merged = sorted((p for p in gh_pages(f"repos/{full}/pulls?state=closed", repo) if p["merged_at"]),
                    key=lambda p: p["merged_at"])
    prs = []
    for p in merged:
        if "covered" in known.get(str(p["number"]), {}):
            prs.append(known[str(p["number"])])
            continue
        bodies = [c["body"] for c in gh_pages(f"repos/{full}/issues/{p['number']}/comments", repo)]
        t, opened = (int(datetime.fromisoformat(p[k].replace("Z", "+00:00")).timestamp()) for k in ("merged_at", "created_at"))
        prs.append({"n": p["number"], "t": t, "title": p["title"][:100]} | records(bodies)
                   | review_facts(bodies, p["head"]["sha"], opened, t))
    return prs


@cache
def budget_check():  # noqa: ANN201
    """The collection's bin/check-word-budgets, so both read `.word-budgets` the same way; None in a skill installed alone."""
    path = str(Path(__file__).resolve().parents[3] / "bin/check-word-budgets")
    if not Path(path).is_file():
        return None
    spec = importlib.util.spec_from_loader("budgets", importlib.machinery.SourceFileLoader("budgets", path))
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def at_budget(files: dict[str, dict[str, int]]) -> dict[str, int]:
    """Files over their comment budget, by the repo's `.word-budgets`."""
    text = files.get(".word-budgets", {}).get("budgets")
    if not isinstance(text, str):
        return {}
    if (check := budget_check()) is None:
        return {}
    try:
        _, density = check.parse(text, ".word-budgets")
    except SystemExit:  # a malformed file in old history must not stop the whole trend
        return {}
    if not density:  # no comment budgets yet: the count starts when the rule does, not at zero
        return {}
    over = 0
    for path, m in files.items():
        lines = m.get("code_lines", 0) + m.get("test_lines", 0)
        if (d := check.budget_of(path, density)) is not None and lines and m.get("comment_words", 0) * 100 / lines > d:
            over += 1
    return {"over_comment_budget": over}


def measured(m: dict[str, int], k: str) -> float:
    """A measure at one commit; comment density is words per 100 lines of code and tests, so it moves only when
    prose outgrows the code it sits in; test ratio is test lines per line of code, so it moves only when tests
    outgrow what they test."""
    if k == "test_ratio":
        return round(m.get("test_lines", 0) / m["code_lines"], 2) if m.get("code_lines") else 0
    if k != "comment_density":
        return m.get(k, 0)
    lines = m.get("code_lines", 0) + m.get("test_lines", 0)
    return round(m.get("comment_words", 0) * 100 / lines, 1) if lines else 0


def series(points: list[dict], prs: list[dict]) -> dict[str, list[list]]:
    """Each measure as [time, value, label] rows; PR measures as rolling values over recent PRs."""
    out: dict[str, list[list]] = {}
    for k in (*SHOWN, *ALLOW):
        if k in PER_PR:
            continue
        rows = [[p["t"], measured(p["m"], k), f"{p['sha'][:7]} {p['title']}"] for p in points
                if k != "over_comment_budget" or k in p["m"]]
        if any(r[1] for r in rows):
            out[k] = rows
    reviewed = [p for p in prs if p["rounds"]]
    # Gate time is compared over one command, the usual one of the last ten gated PRs: a PR that also ran a slower
    # suite is no slowdown, and a repo that changes its gate starts over on the new one
    gated = [p for p in prs if p.get("gate_cpu")]
    usual = Counter(p.get("gate_cmd") for p in gated[-10:]).most_common(1)[0][0] if gated else None
    for k, field, pool, roll in (("review_rounds", "rounds", reviewed, 10), ("must_fix", "must_fix", reviewed, 10),
                                 ("gate_cpu", "gate_cpu", [p for p in gated if p.get("gate_cmd") == usual], 5)):
        rows = []
        for i, p in enumerate(pool):
            recent = [q[field] for q in pool[max(0, i - roll + 1): i + 1]]
            value = median(recent) if k == "gate_cpu" else sum(recent) / len(recent)
            rows.append([p["t"], round(value, 2), f"#{p['n']} {p['title']} ({p[field]})"])
        if rows:
            out[k] = rows
    return out


def purges(points: list[dict]) -> list[list]:
    """[time, label] of each commit that cut 5% or more of any measure counting 100 or more: one check or one
    pasted block fewer is a cut of its own measure, not a purge of the repo."""
    return [[b["t"], f"{b['sha'][:7]} {b['title']}"] for a, b in zip(points, points[1:])
            if any(v >= 100 and b["m"].get(k, 0) <= 0.95 * v for k, v in a["m"].items())]


def events(points: list[dict]) -> list[list]:
    """[time, label, {measure: [before, after]}] of each commit that grew a measure STEP% or cut it 5%."""
    out = []
    for a, b in zip(points, points[1:]):
        moved = {k: [x, y] for k in (*SHOWN, *ALLOW) if k not in PER_PR
                 for x, y in [(measured(a["m"], k), measured(b["m"], k))]
                 if (y >= x * (1 + STEP / 100) and y > x) or y <= 0.95 * x and x}
        if moved:
            out.append([b["t"], f"{b['sha'][:7]} {b['title']}", moved])
    return out


def opening(times: list[int], cut: int | None) -> int:
    """Where growth is counted from: the end of the purge's day, since what its later commits put back is part of
    the purge; with no purge, the 14th last day with a commit, so an idle repo keeps its baseline."""
    return (cut // DAY + 1) * DAY if cut else sorted({t // DAY for t in times})[-14:][0] * DAY


def status(rows: list[list], name: str, allow: float) -> dict:
    cur = rows[-1][1]
    if name in CEILINGS:
        level = "ok" if cur <= allow else "amber" if cur <= 2 * allow else "red"
        return {"now": cur, "allow": allow, "status": level}
    days = sorted({r[0] // DAY for r in rows})  # days with a commit: an idle repo earns no allowance and keeps its baseline
    cuts = [b[0] for a, b in zip(rows, rows[1:]) if a[1] and b[1] <= 0.95 * a[1]]
    start = opening([r[0] for r in rows], cuts[-1] if cuts else None)
    low = min([r for r in rows if r[0] < start][-1:] + [r for r in rows if r[0] >= start], key=lambda r: (r[1], r[0]))
    base = low[1] if name in LIMITS and low[1] > 0 else max(low[1], 1)  # ratios run below 1
    grown = (cur - low[1]) / base * 100
    if name in LIMITS:
        budget = allow
        before = [r for r in rows if low[0] <= r[0] < days[-7:][0] * DAY]  # the value a week of work ago
        ahead = grown + (cur - (before[-1][1] if before else low[1])) / base * 100 > budget
    else:
        worked = len({r[0] // DAY for r in rows if r[0] > low[0]})
        budget, ahead = max(allow, 100 / max(low[1], 1)) * max(worked, 7) / 7, False  # one more a week is fine
    level = "ok" if grown <= budget and not ahead else "amber" if grown <= 2 * budget and budget or ahead and grown <= budget else "red"
    return {"now": cur, "low": low[:2], "grown": round(grown, 1), "budget": round(budget, 1),
            "allow": allow, "status": level} | ({"limit": True} if name in LIMITS else {})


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
        old = cache["repos"].get(name, {}) if cache.get("version") == VERSION else {}  # PRs read again
        points, prs = commits(repo), old.get("prs", [])
        if a.prs:
            try:
                prs = pull_requests(repo, {str(p["n"]): p for p in prs})
            except (subprocess.CalledProcessError, FileNotFoundError, AttributeError) as e:
                print(f"{name}: no PR measures, GitHub not reachable ({e})", file=sys.stderr)
        rows = series(points, prs)
        cuts = purges(points)
        st = {k: status(v, k, allow[k]) for k, v in rows.items() if k in allow}
        # Where the page's zoom starts; it counts growth and bands from the view's start, a status from its own low
        since = min(opening([p["t"] for p in points], cuts[-1][0] if cuts else None), points[-1]["t"])
        url = f"https://github.com/{full}" if (full := slug(repo)) else None  # the page links commits and PRs here
        cache["repos"][name] = {"prs": prs, "series": rows, "status": st, "purges": cuts, "since": since, "url": url,
                               "events": events(points), "review": weekly(prs)}
        print(f"{name} @ {points[-1]['sha'][:7]}")
        for k, s in st.items():
            worst = max(worst, ["ok", "amber", "red"].index(s["status"]))
            if k in CEILINGS:
                print(f"  {s['status']:<6}{k:<15}{s['now']:>10,} (ceiling {s['allow']})")
            else:
                print(f"  {s['status']:<6}{k:<15}{s['now']:>10,}  low {s['low'][1]:,}  "
                      f"{s['grown']:+.1f}% (allowed {s['budget']:+.1f}%)")
    cache["generated"], cache["version"] = int(time.time()), VERSION
    if a.json:
        a.json.write_text(json.dumps(cache, separators=(",", ":")))
    if a.html:
        view = {"generated": cache["generated"], "version": VERSION, "source": slug(str(Path(__file__).parent)),
                "repos": {n: {k: r.get(k) for k in ("series", "status", "purges", "since", "url", "events", "review")}
                          for n, r in cache["repos"].items()}}
        page = Path(__file__).with_name("trend.html").read_text()
        data = json.dumps(view, separators=(",", ":")).replace("<", "\\u003c")  # a title holding </script>
        a.html.write_text(page.replace("/*DATA*/null", data))
    return 1 if worst == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
