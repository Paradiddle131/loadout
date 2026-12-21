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
    assert trend.measure("model/okf/terms/award.md", "one two") == {}  # a glossary kept as Markdown is data
    assert trend.measure("Makefile", ".PHONY: a\na: b\nb:\nX := 1\n") == {"targets": 2}
    make = "check: lint test\nlint:\ntest: export X := 1\ntest: lint\nup:\n"  # a variable line is no second target
    assert trend.measure("Makefile", make) == {"checks": 2, "targets": 2}
    recipe = "\tsetup the thing; run the long step with its flags; tear it down\n"
    assert trend.measure("Makefile", "".join(f"t{i}:\n{recipe}" for i in range(4))) == {"targets": 4, "copied_lines": 2}
    assert trend.measure("bin/run", "#!/bin/sh\n" + recipe * 3)["copied_lines"] == 1  # a script named without a suffix
    assert "copied_lines" not in trend.measure("tests/test_x.py", recipe * 4)  # tests repeat themselves by design
    script = "#!/usr/bin/env python3\n# says hi\nprint(1)\n"
    assert trend.measure("bin/check-x", script) == {"checks": 1, "comment_words": 2, "code_lines": 1}


def test_status_levels_and_a_rise_from_zero():
    rows = [[0, 100, ""], [DAY, 50, "purge"], [2 * DAY, 51, ""]]
    assert trend.status(rows, "doc_words", 5)["status"] == "ok"
    assert trend.status(rows[:2] + [[2 * DAY, 54, ""]], "doc_words", 5)["status"] == "amber"
    assert trend.status(rows[:2] + [[2 * DAY, 56, ""]], "doc_words", 5)["status"] == "red"
    assert trend.status([[0, 9, ""], [DAY, 0, ""], [2 * DAY, 500, ""]], "doc_words", 5)["status"] == "red"
    assert [trend.status([[0, v, ""]], "review_rounds", 2)["status"] for v in (2, 3.5, 4.5)] == ["ok", "amber", "red"]


def test_a_pace_counts_days_with_a_commit_and_a_purge_ends_with_its_day():
    idle = [[0, 20, ""], [DAY, 10, "purge"], [70 * DAY, 13, ""]]  # ten idle weeks earn nothing: one week's 10% is allowed
    assert trend.status(idle, "checks", 5)["status"] == "red"
    busy = idle[:2] + [[d * DAY, 10, ""] for d in range(2, 23)] + [[70 * DAY, 13, ""]]  # 22 days of work: 31%
    assert trend.status(busy, "checks", 5)["status"] == "ok"
    same_day = [[0, 100, ""], [DAY, 50, "purge"], [DAY + 60, 54, "its follow-up"], [2 * DAY, 55, ""]]
    assert trend.status(same_day, "rules_words", 10)["low"] == [DAY + 60, 54]
    assert trend.opening([0, DAY + 60, 2 * DAY], DAY + 60) == 2 * DAY
    quiet = [[0, 3, ""], [DAY, 5, ""], [300 * DAY, 5, ""], [301 * DAY, 6, ""]]  # no purge: the low is looked for over days of work
    assert trend.status(quiet, "checks", 5)["low"] == [0, 3]


def test_a_ratio_has_a_fixed_limit_and_a_count_that_must_not_rise_is_red_at_one():
    cut = [[0, 3.0, ""], [DAY, 2.0, "purge"]]
    later = lambda v: cut + [[d * DAY, v, ""] for d in range(2, 10)]  # the rise is over a week of work old
    assert [trend.status(later(v), "test_ratio", 5)["status"] for v in (2.09, 2.15, 2.3)] == ["ok", "amber", "red"]
    assert trend.status(later(2.0) + [[70 * DAY, 2.09, ""]], "test_ratio", 5)["status"] == "amber"  # 4.5% in one day of work
    assert trend.status(cut + [[2 * DAY, 2.04, ""]], "doc_words", 10)["status"] == "ok"
    gate = lambda v: [[0, 100, ""]] + [[d * DAY, v, ""] for d in range(1, 10)]  # a slower machine costs a quarter more
    assert [trend.status(gate(v), "gate_cpu", trend.ALLOW["gate_cpu"])["status"] for v in (125, 160, 210)] == ["ok", "amber", "red"]
    assert [trend.status([[0, 4, ""], [DAY, n, ""]], "over_comment_budget", 0)["status"] for n in (3, 4, 5)] == ["ok", "ok", "red"]
    assert trend.measured({"test_lines": 230, "code_lines": 100}, "test_ratio") == 2.3
    assert trend.status([[0, 0.9, ""], [DAY, 0.6, "purge"], [2 * DAY, 0.69, ""]], "test_ratio", 5)["status"] == "red"


def test_records_count_rounds_findings_and_gate_time():
    fail = "🤖 Review: fail\n<!-- loadout:review sha=a state=failure -->\n## Must-fix\n### COR-1\n### COR-2\n## Nits\n### N-1\n"
    passed = "🤖 Review: pass\n<!-- loadout:review sha=b state=success -->\nRound 1 (a) FAIL: x, y.\n"
    gates = ["🤖 Gates: failure\nafter 90 s, 300 CPU s", "🤖 Gates: success\n- Command: `make check`\nafter 42 s, 120 CPU s"]
    assert trend.records([fail, passed, *gates]) == {"rounds": 2, "must_fix": 2, "gate_cpu": 120, "gate_cmd": "make check"}
    assert trend.records([passed, "🤖 Gates: success\nafter 42 s"]) == {"rounds": 2, "must_fix": 2, "gate_cpu": None, "gate_cmd": None}
    prs = [{"n": n, "t": n, "title": "", "rounds": 0, "gate_cpu": cpu, "gate_cmd": cmd}
           for n, (cpu, cmd) in enumerate([(100, "make check"), (300, "make check && make slow"), (110, "make check")])]
    assert [r[1] for r in trend.series([], prs)["gate_cpu"]] == [100, 105]  # the PR that also ran a slower suite is left out
    moved = [{"n": n, "t": n, "title": "", "rounds": 0, "gate_cpu": 100 if n < 30 else 200 + n, "gate_cmd": "old" if n < 30 else "new"}
             for n in range(40)]
    assert [r[1] for r in trend.series([], moved)["gate_cpu"]][0] == 230  # the gate changed for good: the new one is judged


def test_weekly_review_counts_a_pass_only_on_the_merged_head():
    fail = "🤖 Review: fail\n<!-- loadout:review sha=a state=failure tier=sensitive -->"
    stale = "🤖 Review: pass\n<!-- loadout:review sha=a state=success tier=standard -->"  # more commits landed after
    head = ("🤖 Review: pass\n<!-- loadout:review sha=b state=success tier=sensitive reviewed=b -->\n"
            "<!-- loadout:review:round round=2 lens=a:opus:low:1000:90:1 lens=b:opus:low:500:30:0 lens=c:bad -->\n" + stale)
    skip = "🤖 Review: pass\n<!-- loadout:review sha=d state=success tier=routine depth=none -->"
    quoted = "As the guard wants: " + stale  # a person quoting a record is no record
    monday = 4 * DAY + 100 * 7 * DAY
    prs = [{"t": monday + i * DAY} | trend.records(b) | trend.review_facts(b, sha, monday, monday + i * DAY)
           for i, (b, sha) in enumerate([([quoted, fail, head], "b"), ([stale], "c"), ([skip], "d")])]
    prs.append({"t": monday + 7 * DAY} | trend.records([]) | trend.review_facts([], "e", monday, monday + 7 * DAY))
    assert trend.review_facts([head, head], "b", 0, 60)["tokens"] == 1500  # a re-record after a merge counts once
    assert trend.weekly(prs) == [[monday, 3, 67, 50, 1.5, 0, 50, 1440, 1500, 2], [monday + 7 * DAY, 1, 0, None, None, None, None, 10080, None, None]]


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


FIRST_DOC = ("--allow", "doc_words=300")  # the repo's first document is two words, up from none


def regrowth_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "remote", "add", "origin", "https://github.com/example-owner/example-repo.git")
    commit(repo, 20_000, {"a.py": "# " + "word " * 100 + "\nx = 1\n", "check-a": "x=1\n", "check-b": "x=1\n"})
    commit(repo, 20_001, {"a.py": "# " + "word " * 10 + "\nx = 1\n"})  # the purge
    git(repo, "checkout", "-qb", "side")
    commit(repo, 20_001, {"notes.md": "side words"}, "side branch, not on the first-parent line")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "</script><b>merged</b>", "side", when=20_002 * DAY)
    commit(repo, 20_003, {"a.py": "# " + "word " * 13 + "\nx = 1\n"}, "Grow comments (#7)")  # +30% in two days
    commit(repo, 20_004, {"check-b": None}, "x" * 120 + " (#8)")  # an unrelated cut, its PR kept through the cut
    return repo


def test_regrowth_stays_red_through_an_unrelated_cut(tmp_path):
    repo = regrowth_repo(tmp_path)
    done = run(repo, tmp_path / "t.json", "--allow", "comment_density=5", *FIRST_DOC)
    assert done.returncode == 1, done.stdout + done.stderr
    data = json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]
    assert data["status"]["comment_density"]["status"] == "red"
    assert len(data["series"]["comment_density"]) == 5  # the side commit is no point of its own
    assert [t for t, _ in data["purges"]] == [20_001 * DAY]  # dropping one check of two is no purge of the repo
    assert data["since"] == 20_002 * DAY  # the page opens where the purge's day ended
    assert "</script><b>" not in (tmp_path / "t.html").read_text()
    assert data["series"]["comment_density"][-1][2].endswith("x… (#8)")

    assert run(repo, tmp_path / "t.json", "--allow", "comment_density=30", *FIRST_DOC).returncode == 0
    last = tmp_path / "last"
    last.mkdir()
    git(last, "init", "-q", "-b", "main")
    commit(last, 20_000, {"a.md": "w " * 200})
    commit(last, 20_001, {"a.md": "w " * 10})
    run(last, tmp_path / "l.json")
    assert json.loads((tmp_path / "l.json").read_text())["repos"]["last"]["since"] == 20_001 * DAY  # a purge today: the page opens at it


def test_a_new_version_reads_prs_again_and_a_merged_pr_takes_its_title(tmp_path):
    repo = regrowth_repo(tmp_path)
    git(repo, "checkout", "-qb", "pr")
    commit(repo, 20_005, {"b.md": "two words"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge pull request #9 from x/pr\n\nAdd b", "pr", when=20_005 * DAY)
    old = {"version": trend.VERSION - 1, "repos": {"repo": {"prs": [{"n": 1}]}, "gone": {"prs": []}}}
    (tmp_path / "t.json").write_text(json.dumps(old))
    run(repo, tmp_path / "t.json")
    data = json.loads((tmp_path / "t.json").read_text())
    assert data["version"] == trend.VERSION and data["repos"]["repo"]["prs"] == []
    assert data["repos"]["repo"]["series"]["doc_words"][-1][2].endswith(" Add b (#9)")
    assert f'"version":{trend.VERSION}' in (tmp_path / "t.html").read_text()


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
  const marks = await p.$$eval('#svg path[fill="var(--mute)"]', a => a.map(e => e.getBoundingClientRect().x + 6));
  await p.mouse.move(marks[2] + 3, f.y + 200); out.step = await p.textContent("#tip"); out.marks = marks.length;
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
    run(regrowth_repo(tmp_path), tmp_path / "t.json", "--allow", "comment_density=5", *FIRST_DOC)
    page = tmp_path / "t.html"  # as if made just after the last commit, so the chart spans days 20,000 to 20,005
    page.write_text(re.sub(r'"generated":\d+', f'"generated":{20_005 * DAY}', page.read_text()))
    (tmp_path / "page.cjs").write_text(PAGE)
    done = subprocess.run(["node", str(tmp_path / "page.cjs"), str(tmp_path / "t.html")], capture_output=True, text=True)
    out = json.loads(done.stdout or "{}")
    assert out.get("first", "").startswith("Comment words"), done.stderr  # the one red measure
    assert out["pinned"] == "pinned"
    assert "(zoomed)" in out["zoomed"]
    assert "Comment words / 100 lines1,300+30%✕ 6.0×" in out["tip"]  # 10 words a line at the start, 13 now
    assert out["unpinned"]
    repo = "https://github.com/example-owner/example-repo/"
    assert [u.rsplit("/", 1)[0] + "/" for u in out["links"]] == [repo + "commit/", repo + "pull/"]
    assert out["links"][1].endswith("/7")
    assert out["focused"] == 1
    assert out["marks"] == 4  # the purge, a first doc, the 30% growth and the unrelated cut
    assert "Grow comments" in out["step"] and "This commit: Comment words / 100 lines 1,000 → 1,300" in out["step"]
    assert "NaN" not in out["svg"] and out["scale"] == "auto"


def test_counts_files_over_their_comment_budget_and_shows_sizes_without_a_status(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, 19_999, {".word-budgets": "10 a.md\n", "dense.py": "# one two three\nx = 1\n"})  # no comment budget yet
    commit(repo, 20_000, {".word-budgets": "10 a.md\n10 b.md\n50/100 *.py\n", "a.md": "w " * 10, "b.md": "w",
                          "dense.py": "# one two three\nx = 1\n", "lean.py": "x = 1\n", "Makefile": "up:\n"})
    assert run(repo, tmp_path / "t.json").returncode in (0, 1)
    got = json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]
    rows = got["series"]
    assert "full_docs" not in rows and [r[1] for r in rows["over_comment_budget"]] == [1]  # starts with its rule
    assert got["status"]["over_comment_budget"]["status"] == "ok"
    assert "code_lines" in rows and "code_lines" not in got["status"] and "over_comment_budget" in got["status"]
    assert "targets" in rows and "targets" not in got["status"]
    commit(repo, 20_080, {"lean.py": "x = 2\n"})  # ten idle weeks on, the page still opens where the statuses count from
    run(repo, tmp_path / "t.json")
    assert json.loads((tmp_path / "t.json").read_text())["repos"]["repo"]["since"] == 19_999 * DAY
    commit(repo, 20_001, {".word-budgets": "ten a.md\n"})
    (tmp_path / "t.json").unlink()
    assert run(repo, tmp_path / "t.json").returncode in (0, 1)
    assert (tmp_path / "t.json").is_file(), "a malformed budgets file in history stops nothing"


def test_runs_from_the_skill_installed_alone(tmp_path):
    alone = tmp_path / "alone/skills/purge/scripts"
    alone.mkdir(parents=True)
    (alone / "trend.py").write_text(SCRIPT.read_text())
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, 20_000, {".word-budgets": "10 a.md\n", "a.md": "w w"})
    out = tmp_path / "t.json"
    done = subprocess.run([sys.executable, str(alone / "trend.py"), "--repo", str(repo), "--json", str(out)],
                          capture_output=True, text=True)
    assert done.returncode in (0, 1), done.stderr
    assert "doc_words" in json.loads(out.read_text())["repos"]["repo"]["series"]


def test_a_shallow_clone_is_read_from_its_first_commit(tmp_path):
    origin = regrowth_repo(tmp_path)
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(clone)], check=True)
    run(clone, tmp_path / "t.json")
    series = json.loads((tmp_path / "t.json").read_text())["repos"]["clone"]["series"]["comment_density"]
    full = int(subprocess.run(["git", "rev-list", "--count", "--first-parent", "HEAD"], cwd=origin, capture_output=True, text=True).stdout)
    assert len(series) == full > 1
