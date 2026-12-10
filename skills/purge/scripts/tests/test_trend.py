import json
import re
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


def test_weekly_review_counts_a_pass_only_on_the_merged_head():
    fail = "🤖 Review: fail\n<!-- loadout:review sha=a state=failure tier=sensitive -->"
    stale = "🤖 Review: pass\n<!-- loadout:review sha=a state=success tier=standard -->"  # more commits landed after
    head = "🤖 Review: pass\n<!-- loadout:review sha=b state=success tier=sensitive -->\n" + stale  # quotes a marker
    skip = "🤖 Review: pass\n<!-- loadout:review sha=d state=success tier=routine depth=none -->"
    quoted = "As the guard wants: " + stale  # a person quoting a record is no record
    monday = 4 * DAY + 100 * 7 * DAY
    prs = [{"t": monday + i * DAY} | trend.records(b) | trend.review_facts(b, sha, monday, monday + i * DAY)
           for i, (b, sha) in enumerate([([quoted, fail, head], "b"), ([stale], "c"), ([skip], "d")])]
    prs.append({"t": monday + 7 * DAY} | trend.records([]) | trend.review_facts([], "e", monday, monday + 7 * DAY))
    assert trend.weekly(prs) == [[monday, 3, 67, 50, 1.5, 0, 50, 1440], [monday + 7 * DAY, 1, 0, None, None, None, None, 10080]]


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
    git(repo, "remote", "add", "origin", "https://github.com/example-owner/example-repo.git")
    commit(repo, 20_000, {"a.py": "# " + "word " * 100 + "\nx = 1\n", "check-a.sh": "x=1\n", "check-b.sh": "x=1\n"})
    commit(repo, 20_001, {"a.py": "# " + "word " * 10 + "\nx = 1\n"})  # the purge
    git(repo, "checkout", "-qb", "side")
    commit(repo, 20_001, {"notes.md": "side words"}, "side branch, not on the first-parent line")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "</script><b>merged</b>", "side", when=20_002 * DAY)
    commit(repo, 20_003, {"a.py": "# " + "word " * 13 + "\nx = 1\n"}, "Grow comments (#7)")  # +30% in two days
    commit(repo, 20_004, {"check-b.sh": None}, "x" * 120 + " (#8)")  # an unrelated cut, its PR kept through the cut
    return repo


def test_regrowth_stays_red_through_an_unrelated_cut(tmp_path):
    repo = regrowth_repo(tmp_path)
    done = run(repo, tmp_path / "t.json")
    assert done.returncode == 1, done.stdout + done.stderr
    data = json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]
    assert data["status"]["comment_words"]["status"] == "red"
    assert len(data["series"]["comment_words"]) == 5  # the side commit is no point of its own
    assert "</script><b>" not in (tmp_path / "t.html").read_text()
    assert data["series"]["comment_words"][-1][2].endswith("x… (#8)")

    assert run(repo, tmp_path / "t.json", "--allow", "comment_words=30").returncode == 0


PAGE = r"""
const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch(), out = {};
  const open = async store => { const p = await b.newPage();
    if (store) await p.addInitScript(s => localStorage.setItem("bloat-watch", s), JSON.stringify(store));
    await p.goto("file://" + process.argv[2]); return p; };
  let p = await open();
  out.first = await p.textContent("#legend button");
  await p.click("[data-range=all]");
  const f = await p.locator("#fig").boundingBox(), at = r => [f.x + 50 + (f.width - 62) * r, f.y + 200];
  await p.mouse.move(...at(0.3)); await p.mouse.down(); await p.mouse.move(...at(0.7), { steps: 5 }); await p.mouse.up();
  out.zoomed = await p.textContent("#title");
  await p.mouse.move(...at(0.9)); await p.mouse.down(); await p.mouse.up();
  out.pinned = await p.getAttribute("#tip", "class"); out.links = await p.$$eval("#tip a", a => a.map(x => x.href));
  out.tip = await p.textContent("#tip");
  await p.keyboard.press("Escape"); out.unpinned = await p.isHidden("#tip");
  await p.click("#legend button"); out.focused = await p.locator("#svg path.line").count();
  p = await open({ range: ["x", null], scale: "weird" });
  out.svg = await p.innerHTML("#svg"); out.scale = await p.inputValue("#scale");
  console.log(JSON.stringify(out)); await b.close();
})();
"""


def test_page_pins_a_readout_with_links_zooms_and_focuses(tmp_path):
    if subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode:
        pytest.skip("node with playwright not installed")
    run(regrowth_repo(tmp_path), tmp_path / "t.json")
    page = tmp_path / "t.html"  # as if made just after the last commit, so the chart spans days 20,000 to 20,005
    page.write_text(re.sub(r'"generated":\d+', f'"generated":{20_005 * DAY}', page.read_text()))
    (tmp_path / "page.cjs").write_text(PAGE)
    done = subprocess.run(["node", str(tmp_path / "page.cjs"), str(tmp_path / "t.html")], capture_output=True, text=True)
    out = json.loads(done.stdout or "{}")
    assert out.get("first", "").startswith("Comment words"), done.stderr  # the one red measure
    assert out["pinned"] == "pinned"
    assert "(zoomed)" in out["zoomed"]
    assert "Comment words13+30%✕ 3.0×" in out["tip"]  # 10 words at the view's start, 13 now; allowed one word a week
    assert out["unpinned"]
    repo = "https://github.com/example-owner/example-repo/"
    assert [u.rsplit("/", 1)[0] + "/" for u in out["links"]] == [repo + "commit/", repo + "pull/"]
    assert out["links"][1].endswith("/7")
    assert out["focused"] == 1
    assert "NaN" not in out["svg"] and out["scale"] == "auto"
