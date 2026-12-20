#!/usr/bin/env python3
"""Posts one CI report on a PR and keeps it current: each job's time, the tests against the default branch's, the
size measures of purge's trend.py before and after the change, and the lock's package changes.

  ci_report.py --pr <n> --base <sha> --junit <dir> [--audit <file>] [--dry-run]

The default branch's tests come from the newest green push run of the same workflow, as artifacts `tests-*`.

Run it from a GitHub Actions job of the PR's run, in the checked-out head, with `gh` and GH_TOKEN (contents and
actions read, pull-requests write). It runs none of the repo's code: it reads git, JUnit files and the API.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "purge/scripts"))
import trend  # noqa: E402

MARK = "<!-- ci-report by loadout -->"
SIZES = ("code_lines", "test_lines", "tests", "doc_words", "rules_words", "comment_density", "test_ratio",
         "copied_lines", "over_comment_budget", "checks", "targets")


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def seconds(job: dict) -> int:
    end = job.get("completed_at") or job["started_at"]
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(job["started_at"])).total_seconds())


def jobs(repo: str, run: str) -> list[str]:
    out, done = ["| Job | Result | Seconds |", "|---|---|---:|"], []
    for job in json.loads(gh("api", f"repos/{repo}/actions/runs/{run}/jobs?per_page=100"))["jobs"]:
        if job["status"] != "completed":
            continue
        out.append(f"| {job['name']} | {job['conclusion']} | {seconds(job)} |")
        done.append(job)
    for job in done:
        if job["conclusion"] == "failure":
            log = gh("api", f"repos/{repo}/actions/jobs/{job['id']}/logs").splitlines()
            lines = [re.sub(r"^\S+Z ", "", line) for line in log]
            at = next((i for i, line in enumerate(lines) if re.search(r"make: \*\*\* .* Error|^FAILED ", line)), len(lines))
            out += ["", f"<details><summary>{job['name']}: where it failed</summary>", "", "```text",
                    *lines[max(0, at - 15): at + 1], "```", "</details>"]
    return out


def junit(folder: str) -> dict:
    cases = []
    for f in sorted(Path(folder).rglob("*.xml")):
        for case in ET.parse(f).iter("testcase"):
            state = next((c.tag for c in case if c.tag in ("failure", "error", "skipped")), "passed")
            cases.append((float(case.get("time") or 0), f"{case.get('classname')}::{case.get('name')}", state))
    return {"cases": cases, "files": len(list(Path(folder).rglob("*.xml")))}


def main_junit(repo: str) -> dict | None:
    """The JUnit files of the default branch's newest green run of this workflow; None before it has one."""
    branch = json.loads(gh("api", f"repos/{repo}"))["default_branch"]
    found = json.loads(gh("api", f"repos/{repo}/actions/runs?branch={branch}&event=push&status=success&per_page=30"))
    runs = [r["id"] for r in found["workflow_runs"] if r["name"] == os.environ.get("GITHUB_WORKFLOW")]
    folder = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "main-junit"
    if not runs or subprocess.run(["gh", "run", "download", str(runs[0]), "-R", repo, "-p", "tests-*", "-D",
                                   str(folder)], capture_output=True).returncode:
        return None
    return junit(str(folder))


def tests(now: dict, main: dict | None) -> list[str]:
    cases = now["cases"]
    count = {s: sum(1 for c in cases if c[2] == s) for s in ("passed", "failed", "error", "skipped")}
    count["failed"] += sum(1 for c in cases if c[2] == "failure")
    spent = sum(c[0] for c in cases)
    line = f"{len(cases)} tests over {now['files']} runners: " + ", ".join(f"{v} {k}" for k, v in count.items() if v)
    line += f"; {spent:.0f} test seconds"
    if main and main["cases"]:
        before = sum(c[0] for c in main["cases"])
        line += f" ({len(cases) - len(main['cases']):+d} tests, {spent - before:+.0f} s against the default branch)"
    out = [line, "", "| Slowest | Seconds |", "|---|---:|"]
    out += [f"| `{name}` | {t:.1f} |" for t, name, _ in sorted(cases, reverse=True)[:5]]
    bad = [name for _, name, s in cases if s in ("failure", "error")]
    return out + ([f"Failed: `{n}`" for n in bad[:10]] if bad else [])


def sizes(base: str) -> list[str]:
    cat = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    blobs: dict = {}
    before, after = trend.snapshot(".", base, cat, blobs), trend.snapshot(".", "HEAD", cat, blobs)
    cat.stdin.close()  # type: ignore[union-attr]
    out = ["| Measure | Before | After | Change |", "|---|---:|---:|---:|"]
    for k in SIZES:
        a, b = trend.measured(before, k), trend.measured(after, k)
        if a != b:
            pct = f" ({(b - a) * 100 / a:+.1f}%)" if a else ""
            out.append(f"| {k} | {a:g} | {b:g} | {b - a:+g}{pct} |")
    return out if len(out) > 2 else ["No size measure moved."]


def packages(base: str) -> list[str]:
    def lock(ref: str) -> dict[str, str]:
        text = subprocess.run(["git", "show", f"{ref}:uv.lock"], capture_output=True, text=True).stdout
        return {p["name"]: p.get("version", "?") for p in tomllib.loads(text).get("package", [])} if text else {}

    a, b = lock(base), lock("HEAD")
    moved = [f"{n} {a.get(n, '—')} → {b.get(n, '—')}" for n in sorted(a.keys() | b.keys()) if a.get(n) != b.get(n)]
    return [f"{len(b)} locked packages ({len(b) - len(a):+d}): " + ", ".join(moved)] if moved else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--junit", required=True)
    ap.add_argument("--audit")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    repo, run = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    body = [MARK, f"🤖 CI report for `{subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()}`"
            f" ([run]({os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{run}))", "",
            *jobs(repo, run), "", "**Tests**", "", *tests(junit(a.junit), main_junit(repo)), "",
            "**Size** (purge's trend measures, base against this head)", "", *sizes(a.base)]
    deps = packages(a.base)
    if a.audit and Path(a.audit).is_file():
        deps.append("Audit: " + (Path(a.audit).read_text().strip().splitlines() or ["no output"])[-1])
    if deps:
        body += ["", "**Dependencies**", "", *deps]
    text = "\n".join(body) + "\n"
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text(text)
    if a.dry_run:
        print(text)
        return 0
    mine = [c for c in json.loads(gh("api", f"repos/{repo}/issues/{a.pr}/comments?per_page=100"))
            if MARK in c["body"] and c["user"]["type"] == "Bot"]
    if mine:
        gh("api", "-X", "PATCH", f"repos/{repo}/issues/comments/{mine[-1]['id']}", "-f", f"body={text}")
    else:
        gh("api", "-X", "POST", f"repos/{repo}/issues/{a.pr}/comments", "-f", f"body={text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
