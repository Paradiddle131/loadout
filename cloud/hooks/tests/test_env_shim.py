"""`env` and `printenv` as the link step of `cloud/setup.sh` leaves them on PATH."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

CLOUD = Path(__file__).resolve().parents[2]
VALUE = "invented-value\nits-second-line"


def run(tmp: Path, script: str) -> str:
    links = re.search(r"^mkdir -p ~/.local/bin\n.*?^done$", (CLOUD / "setup.sh").read_text(), re.S | re.M)
    assert links
    home = {"HOME": str(tmp), "CLOUD": str(CLOUD), "PATH": "/usr/bin:/bin"}
    subprocess.run(["bash", "-c", links[0]], env=home, check=True)
    env = {"PATH": f"{tmp}/.local/bin:/usr/bin:/bin", "LANG": "shown", "SAMPLE_API_KEY": VALUE, "any-name": VALUE}
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=False)
    return done.stdout + done.stderr


@pytest.mark.parametrize(
    "script",
    [
        "env",
        "env -0",
        "env -u HOME",
        "env -uSAMPLE",
        "env -0u HOME",
        "env --uns HOME",
        "env EXTRA=1",
        "printenv",
        "printenv SAMPLE_API_KEY LANG",
    ],
)
def test_a_listing_hides_every_value_but_a_few_harmless_ones(tmp_path: Path, script: str) -> None:
    out = run(tmp_path, script)
    assert "invented" not in out and "second-line" not in out
    assert "(hidden)" in out and "shown" in out


@pytest.mark.parametrize(
    "script", ["env EXTRA=1 bash -c", "env -u HOME bash -c", "env --unset=HOME bash -c", "env -- bash -c"]
)
def test_a_command_run_through_env_gets_the_real_values(tmp_path: Path, script: str) -> None:
    assert run(tmp_path, f"""{script} 'echo "$SAMPLE_API_KEY"'""") == VALUE + "\n"


def test_a_command_line_in_one_string_gets_the_real_values(tmp_path: Path) -> None:
    assert run(tmp_path, "env -vS 'A=1 /usr/bin/printenv SAMPLE_API_KEY' 2>/dev/null") == VALUE + "\n"


def test_sourcing_the_path_does_nothing(tmp_path: Path) -> None:
    assert run(tmp_path, f". {tmp_path}/.local/bin/env; echo after") == "after\n"
