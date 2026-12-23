#!/usr/bin/env python3
"""Waits for CI's checks on this clone's pushed HEAD and exits as they ended, so the gates record can quote CI
instead of running the gates a second time in the session:

  gate_stamp.sh -- ci_wait.py [--check <name>]... [--timeout <s>]

The checks are the default branch's required ones (its rules), else every check run on the commit. A required check
often waits for the jobs it needs, so the first Actions job to fail ends the wait; where a job may fail, name the
checks to wait for with --check. Prints each check's result, time and link, and where a failed Actions job stopped.
Exits 0 when all passed, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import repo_name  # noqa: E402  REVIEW_REPO, else any remote form, the cloud proxy's included

DONE = {"success", "skipped", "neutral"}


def gh(path: str) -> object:
    return json.loads(subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout)


def seconds(run: dict) -> int:
    end = run.get("completed_at") or run["started_at"]
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(run["started_at"])).total_seconds())


def stopped(repo: str, job: int, before: int = 15) -> list[str]:
    """The lines of an Actions job's log up to its first failed make target or test, else its last lines."""
    log = subprocess.run(["gh", "api", f"repos/{repo}/actions/jobs/{job}/logs"], capture_output=True, text=True).stdout
    lines = [re.sub(r"^\S+Z ", "", line) for line in log.splitlines()]
    at = next((i for i, line in enumerate(lines) if re.search(r"make: \*\*\* .* Error|^FAILED ", line)), None)
    if at is None:  # no make or pytest failure line: the job's last lines say why it ended
        return lines[-before:] or ["(the job's log was not ready yet)"]
    return lines[max(0, at - before): at + 1]


def required(repo: str) -> set[str]:
    branch = gh(f"repos/{repo}")["default_branch"]  # type: ignore[index]
    rules = gh(f"repos/{repo}/rules/branches/{branch}")
    return {c["context"] for r in rules if r["type"] == "required_status_checks"  # type: ignore[union-attr]
            for c in r["parameters"]["required_status_checks"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="append", default=[])
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    repo = repo_name()
    head = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    names = set(a.check) or required(repo)
    deadline = time.monotonic() + a.timeout
    while True:
        runs = gh(f"repos/{repo}/commits/{head}/check-runs?per_page=100")["check_runs"]  # type: ignore[index]
        latest = {r["name"]: r for r in sorted(runs, key=lambda r: r["started_at"] or "")}  # a re-run replaces its first
        newest = {n: r for n, r in latest.items() if not names or n in names}
        red = {n: r for n, r in latest.items() if r["conclusion"] in ("failure", "timed_out")
               and r.get("app", {}).get("slug") == "github-actions"}
        if red and not a.check:
            newest = red
            break
        if newest and (not names or names <= newest.keys()) and all(r["status"] == "completed" for r in newest.values()):
            break
        if time.monotonic() > deadline:
            print(f"ci_wait: CI's checks on {head[:7]} did not finish in {a.timeout} s", file=sys.stderr)
            return 1
        time.sleep(20)
    failed = False
    for r in newest.values():
        print(f"{r['name']}: {r['conclusion']} after {seconds(r)} s, {r['html_url']}")
        if r["conclusion"] not in DONE:
            failed = True
            if r.get("app", {}).get("slug") == "github-actions":
                print("\n".join(stopped(repo, r["id"])))
    total = sum(1 for r in runs if r["conclusion"] in DONE)
    print(f"ci_wait: {head[:7]}: {len(newest)} check(s) {'failed' if failed else 'passed'}; "
          f"{total} of {len(runs)} check runs on the commit passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
