"""cloud/githooks/check-portable.sh against a scratch repo."""

from __future__ import annotations

import subprocess
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "check-portable.sh"


def test_without_a_github_origin_the_audit_fails_and_a_commit_is_told(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True)

    def check(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["bash", str(CHECK), *args, str(tmp_path)], capture_output=True, text=True)

    git("init", "-q")
    (tmp_path / "a.txt").write_text("by example-owner\n")
    git("add", ".")
    audit, staged = check("--all"), check()
    assert audit.returncode == 1 and "NOT checked" in audit.stderr
    assert staged.returncode == 0 and "NOT checked" in staged.stderr
    git("remote", "add", "origin", "https://github.com/example-owner/example-repo.git")
    assert "a.txt:1:by example-owner" in check("--all").stdout
    assert check().returncode == 1
