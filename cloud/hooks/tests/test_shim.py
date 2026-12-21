"""cloud/shim.sh as gh and bq on PATH, in front of fakes that log their arguments."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SHIM = Path(__file__).resolve().parents[2] / "shim.sh"


@pytest.fixture
def bin_(tmp_path: Path) -> Path:
    shims, real = tmp_path / "shims", tmp_path / "real"
    shims.mkdir()
    real.mkdir()
    for tool in ("gh", "bq"):
        (shims / tool).symlink_to(SHIM)
        fake = real / tool
        fake.write_text(f'#!/bin/sh\necho "$*" >> {tmp_path}/ran\necho "{{}}"\n')
        fake.chmod(0o755)
    return tmp_path


def run(tmp: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{tmp}/shims:{tmp}/real:/usr/bin:/bin"}
    return subprocess.run(list(argv), env=env, cwd=tmp, capture_output=True, text=True)


def ran(tmp: Path) -> str:
    return (tmp / "ran").read_text() if (tmp / "ran").exists() else ""


def test_a_merge_put_whose_records_cannot_be_read_is_refused(bin_: Path) -> None:
    out = run(bin_, "gh", "api", "-X", "PUT", "repos/o/r/pulls/7/merge")
    assert out.returncode == 1 and "merge-guard: refused" in out.stderr
    assert "/merge" not in ran(bin_)


def test_other_gh_calls_reach_the_real_gh(bin_: Path) -> None:
    assert run(bin_, "gh", "api", "repos/o/r/pulls/7/merge").returncode == 0
    assert "repos/o/r/pulls/7/merge" in ran(bin_)


def test_an_uncapped_query_is_refused_and_a_listing_runs(bin_: Path) -> None:
    out = run(bin_, "bq", "query", "select 1")
    assert out.returncode == 1 and "GCP $0 guard" in out.stderr and "query" not in ran(bin_)
    assert run(bin_, "bq", "ls").returncode == 0 and ran(bin_) == "ls\n"
