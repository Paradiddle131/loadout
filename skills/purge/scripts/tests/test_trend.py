import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "trend.py"
sys.path.insert(0, str(SCRIPT.parent))
import trend  # noqa: E402

DAY = 86400


def test_measure_splits_code_prose_and_tests():
    src = '"""Module doc here."""\n# two words\nx = 1  # trailing note\n\ndef f():\n    """Say hi."""\n    return x\n'
    assert trend.measure("pkg/mod.py", src) == {"comment_words": 9, "code_lines": 3}
    assert trend.measure("tests/test_mod.py", "def test_a():\n    pass\n")["tests"] == 1
    assert trend.measure("skills/x/SKILL.md", "one two three") == {"rules_words": 3}
    assert trend.measure("README.md", "one two") == {"doc_words": 2}
    assert trend.measure("Makefile", ".PHONY: a\na: b\nb:\nX := 1\n") == {"checks": 2}
    script = "#!/usr/bin/env python3\n# says hi\nprint(1)\n"
    assert trend.measure("bin/check-x", script) == {"checks": 1, "comment_words": 2, "code_lines": 1}


def test_status_levels_and_a_rise_from_zero():
    rows = [[0, 100, ""], [DAY, 50, "purge"], [2 * DAY, 51, ""]]
    assert trend.status(rows, "doc_words", 5)["status"] == "ok"
    assert trend.status(rows[:2] + [[2 * DAY, 54, ""]], "doc_words", 5)["status"] == "amber"
    assert trend.status(rows[:2] + [[2 * DAY, 56, ""]], "doc_words", 5)["status"] == "red"
    assert trend.status([[0, 9, ""], [DAY, 0, ""], [2 * DAY, 500, ""]], "doc_words", 5)["status"] == "red"
    assert [trend.status([[0, v, ""]], "review_rounds", 2)["status"] for v in (2, 3.5, 4.5)] == ["ok", "amber", "red"]


def test_records_count_rounds_findings_and_gate_time():
    fail = "🤖 Review: fail\n<!-- loadout:review sha=a state=failure -->\n## Must-fix\n### COR-1\n### COR-2\n## Nits\n### N-1\n"
    passed = "🤖 Review: pass\n<!-- loadout:review sha=b state=success -->\nRound 1 (a) FAIL: x, y.\n"
    gates = ["🤖 Gates: failure\nafter 90 s", "🤖 Gates: success\nafter 42 s"]
    assert trend.records([fail, passed, *gates]) == {"rounds": 2, "must_fix": 2, "gate_seconds": 42}
    assert trend.records([passed]) == {"rounds": 2, "must_fix": 2, "gate_seconds": None}


def git(repo: Path, *args: str, when: int = 0) -> None:
    env = {"GIT_AUTHOR_DATE": f"@{when} +0000", "GIT_COMMITTER_DATE": f"@{when} +0000", "HOME": str(repo),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com"}
    subprocess.run(["git", *args], cwd=repo, check=True, env=env, capture_output=True)


def commit(repo: Path, day: int, files: dict, subject: str = "") -> None:
    for name, text in files.items():
        (repo / name).unlink() if text is None else (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", subject or f"day {day}", when=day * DAY)


def run(repo: Path, out: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo), "--json", str(out),
                           "--html", str(out.with_suffix(".html")), *extra], capture_output=True, text=True)


def regrowth_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, 20_000, {"a.py": "# " + "word " * 100 + "\nx = 1\n", "check-a.sh": "x=1\n", "check-b.sh": "x=1\n"})
    commit(repo, 20_001, {"a.py": "# " + "word " * 10 + "\nx = 1\n"})  # the purge
    git(repo, "checkout", "-qb", "side")
    commit(repo, 20_001, {"notes.md": "side words"}, "side branch, not on the first-parent line")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "</script><b>merged</b>", "side", when=20_002 * DAY)
    commit(repo, 20_003, {"a.py": "# " + "word " * 13 + "\nx = 1\n"})  # +30% in two days
    commit(repo, 20_004, {"check-b.sh": None})  # an unrelated cut
    return repo


def test_regrowth_stays_red_through_an_unrelated_cut(tmp_path):
    repo = regrowth_repo(tmp_path)
    done = run(repo, tmp_path / "t.json")
    assert done.returncode == 1, done.stdout + done.stderr
    data = json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]
    assert data["status"]["comment_words"]["status"] == "red"
    assert len(data["series"]["comment_words"]) == 5  # the side commit is no point of its own
    assert "</script><b>" not in (tmp_path / "t.html").read_text()

    assert run(repo, tmp_path / "t.json", "--allow", "comment_words=30").returncode == 0


PAGE = r"""
const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch(), out = {};
  const open = async store => { const p = await b.newPage();
    if (store) await p.addInitScript(s => localStorage.setItem("bloat-watch", s), JSON.stringify(store));
    await p.goto("file://" + process.argv[2]); return p; };
  let p = await open();
  out.first = await p.textContent("#rows tr td");
  await p.click("#rows tr"); out.focused = await p.locator("#svg path.line").count();
  await p.click("#rangeBtn"); await p.fill(".pop input >> nth=0", "2100-01-01T00:00"); await p.fill(".pop input >> nth=1", "2100-01-02T00:00");
  await p.click(".pop button[type=submit]"); out.stored = await p.evaluate(() => localStorage.getItem("bloat-watch"));
  p = await open({ range: ["x", null], scale: "weird", sort: "bogus" });
  out.svg = await p.innerHTML("#svg"); out.scale = await p.inputValue("#scale");
  console.log(JSON.stringify(out)); await b.close();
})();
"""


def test_page_sorts_riskiest_first_focuses_and_refuses_bad_ranges(tmp_path):
    if subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode:
        pytest.skip("node with playwright not installed")
    run(regrowth_repo(tmp_path), tmp_path / "t.json")
    (tmp_path / "page.cjs").write_text(PAGE)
    done = subprocess.run(["node", str(tmp_path / "page.cjs"), str(tmp_path / "t.html")], capture_output=True, text=True)
    out = json.loads(done.stdout or "{}")
    assert out.get("first") == "Comment words", done.stderr  # the one red measure
    assert out["focused"] == 1
    assert '"range":[' not in (out["stored"] or "")  # a future custom range is refused
    assert "NaN" not in out["svg"] and out["scale"] == "auto"
