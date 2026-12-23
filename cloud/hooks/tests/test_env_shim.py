"""cloud/env-shim.sh as env and printenv on PATH."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

SHIM = Path(__file__).resolve().parents[2] / "env-shim.sh"
VALUE = "invented-value\nits-second-line"


def run(tmp: Path, script: str) -> str:
    for name in ("env", "printenv"):
        (tmp / name).symlink_to(SHIM)
    env = {"PATH": f"{tmp}:/usr/bin:/bin", "SAMPLE_API_KEY": VALUE, "sample_token": VALUE, "PLAIN": "shown"}
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
    return done.stdout + done.stderr


@pytest.mark.parametrize(
    "script",
    ["env", "env | cut -c1-60", "env -0", "env -u HOME", "env EXTRA=1", "printenv", "printenv SAMPLE_API_KEY PLAIN"],
)
def test_a_listing_hides_each_secret_and_shows_the_rest(tmp_path: Path, script: str) -> None:
    out = run(tmp_path, script)
    assert "invented" not in out and "second-line" not in out
    assert "(hidden)" in out and "shown" in out


@pytest.mark.parametrize("script", ["env EXTRA=1 bash -c", "env -u HOME bash -c", "env -- bash -c"])
def test_a_command_run_through_env_gets_the_real_values(tmp_path: Path, script: str) -> None:
    assert run(tmp_path, f"""{script} 'echo "$SAMPLE_API_KEY"'""") == VALUE + "\n"


def test_sourcing_the_path_does_nothing(tmp_path: Path) -> None:
    assert run(tmp_path, f". {tmp_path}/env; echo after") == "after\n"
