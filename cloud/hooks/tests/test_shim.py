"""cloud/shim.sh as gh and bq on PATH, in front of fakes that log their arguments."""

from __future__ import annotations

import os
import shutil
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


HEAD = "a" * 40


@pytest.fixture
def passing(tmp_path: Path) -> Path:
    """The shim beside a merge guard whose check passes on HEAD."""
    cloud = tmp_path / "cloud"
    (cloud / "hooks").mkdir(parents=True)
    shutil.copy(SHIM, cloud / "shim.sh")
    (cloud / "hooks/merge-guard.py").write_text(f"print({HEAD!r})\n")
    (tmp_path / "shims").mkdir()
    (tmp_path / "shims/gh").symlink_to(cloud / "shim.sh")
    (tmp_path / "real").mkdir()
    (tmp_path / "real/gh").write_text(f'#!/bin/sh\necho "$*" >> {tmp_path}/ran\n')
    (tmp_path / "real/gh").chmod(0o755)
    return tmp_path


@pytest.mark.parametrize("method", [["-X", "PUT"], ["-XPUT"], ["-X", "put"], ["--method=put"], []])
def test_a_merge_whose_records_cannot_be_read_is_refused(bin_: Path, method: list[str]) -> None:
    out = run(bin_, "gh", "api", *method, "repos/o/r/pulls/7/merge", "-f", f"sha={HEAD}")
    assert out.returncode == 1 and "merge-guard: refused" in out.stderr
    assert "/merge" not in ran(bin_)


@pytest.mark.parametrize("argv", [["pr", "-R", "o/r", "merge", "7"], ["alias", "set", "p", "api -X PUT repos/o/r/$1/$2"],
                                  ["alias", "import", "a.yml"], ["api", "-X", "POST", "repos/o/r/merges"],
                                  ["api", "-X", "PUT", "repos/o/r/pulls/7/ccr/auto_merge"],
                                  ["--help=false", "alias", "set", "q", "api -X PUT repos/o/r/$2/$3"],
                                  ["-R", "o/r", "pr", "merge", "7"]])
def test_a_merge_by_any_other_route_is_refused(bin_: Path, argv: list[str]) -> None:
    out = run(bin_, "gh", *argv)
    assert out.returncode == 1 and "merge-guard: refused" in out.stderr and argv[-1] not in ran(bin_)


def test_a_defined_alias_is_refused(bin_: Path) -> None:
    (bin_ / "real/gh").write_text(f'#!/bin/sh\necho "$*" >> {bin_}/ran\necho "land: api -X PUT repos/o/r/$1/$2"\n')
    assert run(bin_, "gh", "land", "pulls/7", "merge").returncode == 1 and "pulls/7" not in ran(bin_)


def test_a_checked_merge_goes_only_when_it_names_the_checked_head(passing: Path) -> None:
    merge = ["gh", "api", "-X", "PUT", "repos/o/r/pulls/7/merge"]
    assert run(passing, *merge).returncode == 1
    assert run(passing, *merge, "-f", f"sha={'b' * 40}").returncode == 1
    assert run(passing, *merge, "-f", f"commit_title=sha={HEAD}").returncode == 1
    assert run(passing, *merge, "-f", f"sha={HEAD}", "-f", f"sha={'b' * 40}").returncode == 1
    decoy = ["gh", "api", "-H", "X: repos/o/r/pulls/7/merge", "-X", "PUT", "repos/o/r/pulls/8/merge"]
    assert run(passing, *decoy, "-f", f"sha={HEAD}").returncode == 1
    assert ran(passing) == ""
    assert run(passing, *merge, "-f", "merge_method=squash", "-f", f"sha={HEAD}").returncode == 0
    assert f"sha={HEAD}" in ran(passing)


def test_other_gh_calls_reach_the_real_gh_whatever_the_shim_dir_is_spelled(bin_: Path) -> None:
    env = {**os.environ, "PATH": f"{bin_}/shims/:{bin_}/real:/usr/bin:/bin"}
    out = subprocess.run(["gh", "api", "repos/o/r/pulls/7"], env=env, capture_output=True, text=True, timeout=10)
    assert out.returncode == 0 and ran(bin_) == "api repos/o/r/pulls/7\n"


def test_an_uncapped_query_is_refused_and_a_listing_runs(bin_: Path) -> None:
    out = run(bin_, "bq", "query", "select 1")
    assert out.returncode == 1 and "GCP $0 guard" in out.stderr and "query" not in ran(bin_)
    assert run(bin_, "bq", "ls").returncode == 0 and ran(bin_) == "ls\n"
