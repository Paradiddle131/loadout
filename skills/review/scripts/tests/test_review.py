"""The review scripts against throwaway git repos and a stub `gh` (stub_gh.py): nothing reaches GitHub."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
import plan  # noqa: E402
import record  # noqa: E402
import tiers  # noqa: E402

ID = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
      "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
REVIEW_MD = "## Sensitive\n- `secure/**` — the fences; lenses: control-prober\n"


def sh(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **ID}).stdout.strip()


def commit(repo: Path, files: dict[str, str], msg: str = "c") -> str:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    sh(repo, "add", "-A")
    sh(repo, "commit", "-qm", msg)
    return sh(repo, "rev-parse", "HEAD")


@pytest.fixture
def gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """(repo, stub dir): a clone on branch `work` off `main`, whose remote holds both; `gh` is the stub."""
    remote, repo, fx, bin_dir = (tmp_path / n for n in ("remote.git", "repo", "fx", "bin"))
    for p in (fx, bin_dir):
        p.mkdir()
    (bin_dir / "gh").symlink_to(SCRIPTS / "tests" / "stub_gh.py")
    (SCRIPTS / "tests" / "stub_gh.py").chmod(0o755)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    sh(repo, "remote", "add", "origin", str(remote))
    commit(repo, {"REVIEW.md": REVIEW_MD, "src/a.py": "a = 1\n", "README.md": "hi\n"})
    sh(repo, "push", "-q", "origin", "main")
    sh(repo, "checkout", "-qb", "work")
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("STUB_DIR", str(fx))
    monkeypatch.setenv("REVIEW_REPO", "example-owner/example-repo")
    for k, v in ID.items():
        monkeypatch.setenv(k, v)
    monkeypatch.chdir(repo)
    return repo, fx


def open_pr(repo: Path, fx: Path) -> str:
    head = sh(repo, "rev-parse", "HEAD")
    sh(repo, "push", "-qf", "origin", "work")
    (fx / "pr.json").write_text(json.dumps({"number": 1, "head": {"sha": head},
                                            "base": {"repo": {"default_branch": "main"}}}))
    (fx / "branches.json").write_text(json.dumps({"main": sh(repo, "rev-parse", "origin/main")}))
    (fx / "pulls.json").write_text(json.dumps([{"number": 1}]))
    return head


def planned(repo: Path, files: dict[str, str], **kw: object) -> dict:
    commit(repo, files)
    change = plan.Change("main", "HEAD")
    return plan.make_plan(change, None, True, **kw)


def script(name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(SCRIPTS / name), *args], capture_output=True, text=True)


# Tiers and REVIEW.md


@pytest.mark.parametrize("files, tier", [
    ({"README.md": "more\n"}, "routine"),
    ({"src/a.py": "a = 2\n"}, "standard"),
    ({"docs/CLAUDE.md": "rule\n"}, "sensitive"),
    ({"x/hooks/h.sh": "echo\n"}, "sensitive"),
    ({"secure/f.py": "x\n"}, "sensitive"),
])
def test_paths_decide_the_tier(gh: tuple[Path, Path], files: dict[str, str], tier: str) -> None:
    repo, _ = gh
    commit(repo, files)
    assert script("tier.sh", "--base", "main").stdout.split("\n")[0] == tier


def test_a_file_an_instruction_file_imports_is_sensitive(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    sh(repo, "checkout", "-q", "main")
    commit(repo, {"AGENTS.md": "@rules/style.txt\n", "rules/style.txt": "one\n"})
    sh(repo, "checkout", "-qb", "next")
    commit(repo, {"rules/style.txt": "two\n"})
    assert script("tier.sh", "--base", "main").stdout.startswith("sensitive")


@pytest.mark.parametrize("text", [
    "## Sensitive\n- `a`\n## Sensitive\n- `b`\n",
    "## Routine\nprose\n",
    "## Sensitive\n- `a`; depth: full\n",
    "## Routine\n- `a`; lenses: leak-hunter\n",
    "Depth: deep\n",
])
def test_review_md_refuses_what_it_cannot_read(text: str) -> None:
    with pytest.raises(tiers.Unparsable):
        tiers.parse(text)


def test_an_unparsable_review_md_makes_every_path_sensitive(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    sh(repo, "checkout", "-q", "main")
    commit(repo, {"REVIEW.md": "## Routine\nprose\n"})
    sh(repo, "checkout", "-qb", "next")
    commit(repo, {"src/a.py": "a = 3\n"})
    done = script("tier.sh", "--base", "main")
    assert done.stdout.startswith("sensitive") and "cannot be parsed" in done.stderr


# Plans


def test_a_standard_change_gets_one_lens_at_light(gh: tuple[Path, Path]) -> None:
    p = planned(gh[0], {"src/a.py": "a = 2\n"})
    assert (p["depth"], p["lenses"]) == ("light", ["correctness-reviewer"])


def test_a_routine_change_needs_no_reviewer(gh: tuple[Path, Path]) -> None:
    p = planned(gh[0], {"README.md": "more\n"})
    assert (p["depth"], p["lenses"]) == ("none", [])


def test_a_first_sensitive_review_runs_its_set_and_scope_trimmer(gh: tuple[Path, Path]) -> None:
    p = planned(gh[0], {"secure/f.py": "x\n"})
    assert p["depth"] == "focused"
    assert p["lenses"] == ["correctness-reviewer", "guardrail-reviewer", "control-prober", "scope-trimmer"]


def test_depth_single_runs_one_general_reviewer(gh: tuple[Path, Path]) -> None:
    why = "one line, renames a label"
    p = planned(gh[0], {"src/a.py": "a = 2\n", "x/hooks/h.sh": "echo\n"}, want="single", reason=why)
    assert p["agents"] == ["general-reviewer"]
    with pytest.raises(plan.Refused, match="leak-hunter"):
        plan.make_plan(plan.Change("main", "HEAD"), None, True, "single", why, ["personal-data"])
    with pytest.raises(plan.Refused, match="control-prober"):
        planned(gh[0], {"secure/f.py": "x\n"}, want="single", reason=why)


def test_a_raise_adds_its_lens_and_lifts_a_routine_floor(gh: tuple[Path, Path]) -> None:
    p = planned(gh[0], {"README.md": "more\n"}, raises=["personal-data"])
    assert (p["depth"], p["lenses"]) == ("light", ["leak-hunter"])


def test_a_depth_below_the_floor_needs_a_reason_and_keeps_the_guard_lenses(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    commit(repo, {"secure/f.py": "x\n"})
    change = plan.Change("main", "HEAD")
    with pytest.raises(plan.Refused, match="below the floor"):
        plan.make_plan(change, None, True, want="light")
    with pytest.raises(plan.Refused, match="--reason"):
        plan.make_plan(change, None, True, want="light", reason="small")
    p = plan.make_plan(change, None, True, want="light", reason="test only, adds one fence case")
    assert p["lenses"] == ["correctness-reviewer", "guardrail-reviewer", "control-prober"]
    with pytest.raises(plan.Refused, match="would drop"):
        plan.make_plan(change, None, True, want="none", reason="test only, adds one fence case")


def test_a_fix_round_narrows_to_the_lenses_its_must_fix_came_from(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    reviewed = commit(repo, {"secure/f.py": "x\n", "src/b.py": "b\n"})
    commit(repo, {"src/b.py": "b2\n"})
    change = plan.Change("main", "HEAD")
    p = plan.make_plan(change, (reviewed, "focused", {"leak-hunter"}), False)
    assert p["since"] == reviewed
    assert p["lenses"] == ["correctness-reviewer", "leak-hunter"]


def test_a_fix_round_probes_controls_again_only_for_their_own_must_fix(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    reviewed = commit(repo, {"secure/f.py": "x\n"})
    commit(repo, {"secure/f.py": "y\n"})
    base = ["correctness-reviewer", "guardrail-reviewer"]

    def lenses(since: str, came_from: str, raises: list[str] | None = None) -> list[str]:
        return plan.make_plan(plan.Change("main", "HEAD"), (since, "focused", {came_from}), False, raises=raises)["lenses"]

    assert lenses(reviewed, "correctness-reviewer") == base
    assert lenses(reviewed, "control-prober") == [*base, "control-prober"]
    assert lenses(reviewed, "correctness-reviewer", ["guardrail-check"]) == [*base, "control-prober"]


def test_a_fix_round_probes_a_control_path_no_round_has_read(gh: tuple[Path, Path]) -> None:
    repo, _ = gh
    reviewed = commit(repo, {"secure/f.py": "x\n"})
    commit(repo, {"secure/new.py": "y\n"})
    p = plan.make_plan(plan.Change("main", "HEAD"), (reviewed, "focused", {"correctness-reviewer"}), False)
    assert "control-prober" in p["lenses"]


# The verifier's output


def output(head: str, verdict: str = "PASS", blocking: str = "none", body: str = "No findings") -> str:
    return f"VERDICT: {verdict}\nReviewed: {head}\nBlocking: {blocking}\n\n{body}\n"


@pytest.mark.parametrize("text, why", [
    ("Reviewed: abc1234\nVERDICT: PASS\nBlocking: none\n", "must open"),
    (output("abc1234") + "  VERDICT: FAIL\n", "second"),
    (output("abc1234", "FAIL"), "PASS lists no"),
    (output("abc1234", "FAIL", '[{"ids": "COR-1", "harm": "rows drop"}]'), "no `### COR-1`"),
    (output("abc1234", "FAIL", '[{"ids": "COR-1", "harm": "x"}]', "### COR-1"), "two words"),
])
def test_the_header_refuses_a_bad_output(text: str, why: str) -> None:
    with pytest.raises(plan.Refused, match=why):
        plan.read_output(text)


# Records


def test_verdict_posts_a_record_the_next_round_can_follow(gh: tuple[Path, Path], tmp_path: Path) -> None:
    repo, fx = gh
    commit(repo, {"secure/f.py": "x\n"})
    head = open_pr(repo, fx)
    out = tmp_path / "out.md"
    out.write_text(output(head, "FAIL", '[{"ids": "CTL-1", "harm": "the fence lets spend through"}]',
                          "## Must-fix\n### CTL-1\n- lens: control-prober\n- claim: x"))
    lenses = "correctness-reviewer guardrail-reviewer control-prober scope-trimmer"
    done = script("verdict.sh", "1", "--file", str(out), "--reviewers", "correctness-reviewer")
    assert done.returncode == 2 and "finding-verifier" in done.stderr
    good = ["--usage", "correctness-reviewer:opus-5.6:medium:58,634:137.4:2", "--usage",
            "finding-verifier:opus-5.6:medium:70258:174:1"]
    for bad in (["--usage", "nobody:opus-5.6:low:1:1:0"], ["--usage", "scope-trimmer:op-->us-5:low:1:1:0"], []):
        done = script("verdict.sh", "1", "--file", str(out), "--reviewers", f"{lenses} finding-verifier", *good, *bad)
        assert done.returncode == 2 and ("--usage '" in done.stderr if bad else
                                         "no --usage for control-prober, guardrail-reviewer, scope-trimmer:" in done.stderr)
    nones = [x for n in ("control-prober", "guardrail-reviewer", "scope-trimmer") for x in ("--usage", f"{n}:none")]
    done = script("verdict.sh", "1", "--file", str(out), "--reviewers", f"{lenses} finding-verifier", *good, *nones)
    assert done.returncode == 1, done.stderr
    [c] = json.loads((fx / "comments.json").read_text())
    lines = c["body"].split("\n")
    assert lines[:2] == [
        "🤖 Review: fail (sensitive tier)",
        f"<!-- loadout:review sha={head} state=failure tier=sensitive reviewed={head} depth=focused -->"]
    assert re.fullmatch(r"<!-- loadout:review:round kit=\S+ round=1 mustfix=1 nits=0 preexisting=0 "
                        r"lens=correctness-reviewer:opus-5.6:medium:58634:137:2 lens=finding-verifier:opus-5.6:medium:70258:174:1 "
                        r"lens=control-prober:none lens=guardrail-reviewer:none lens=scope-trimmer:none -->",
                        lines[2]), lines[2]
    assert not any(ln.startswith("- Planned") or ln.startswith("- Round") for ln in lines)
    at = lines.index("| Round | Reviewer | Model | Effort | Tokens | Seconds | Reported | Must-fix | Nits | Pre-existing |")
    assert lines[at + 2:at + 8] == [
        "| 1, focused | correctness-reviewer | Opus 5.6 | medium | 58,634 | 137 | 2 | 0 | 0 | 0 |",
        "| 1, focused | finding-verifier | Opus 5.6 | medium | 70,258 | 174 |  | 0 | 0 | 0 |",
        "| 1, focused | control-prober | not recorded |  |  |  |  | 1 | 0 | 0 |",
        "| 1, focused | guardrail-reviewer | not recorded |  |  |  |  | 0 | 0 | 0 |",
        "| 1, focused | scope-trimmer | not recorded |  |  |  |  | 0 | 0 | 0 |",
        "| 1, focused | Total (2 of 5 recorded) |  |  | 128,892 | 311 | 2 | 1 | 0 | 0 |"]
    commit(repo, {"secure/f.py": "y\n"})
    open_pr(repo, fx)
    p = plan.from_github("1")[0]
    assert (p["since"], p["lenses"]) == (head, ["correctness-reviewer", "guardrail-reviewer", "control-prober"])
    out.write_text(output(p["head"]))
    two = [x for n in ("correctness-reviewer", "guardrail-reviewer", "control-prober")
           for x in ("--usage", f"{n}:opus-5.6:low:100:10:0")] + ["--usage", "finding-verifier:opus-5.6:low:50:5:0"]
    done = script("verdict.sh", "1", "--file", str(out), "--reviewers",
                  "correctness-reviewer guardrail-reviewer control-prober finding-verifier", *two)
    assert done.returncode == 0, done.stderr
    lines = json.loads((fx / "comments.json").read_text())[-1]["body"].split("\n")
    totals = [ln for ln in lines if ln.startswith("| ") and " | Total" in ln or ln.startswith("| All")]
    assert totals == ["| 1, focused | Total (2 of 5 recorded) |  |  | 128,892 | 311 | 2 | 1 | 0 | 0 |",
                      "| 2, focused | Total |  |  | 350 | 35 | 0 | 0 | 0 | 0 |", "| All rounds |  |  |  | 129,242 | 346 |  |  |  |  |"]


def test_a_single_round_needs_only_its_reviewer_and_follows_a_record_without_a_version(gh: tuple[Path, Path],
                                                                                        tmp_path: Path) -> None:
    repo, fx = gh
    out = tmp_path / "out.md"
    single = ["--depth", "single", "--reason", "one line, renames a label", "--reviewers", "general-reviewer"]
    first = commit(repo, {"src/a.py": "a = 2\n"})
    open_pr(repo, fx)
    out.write_text(output(first, "FAIL", '[{"ids": "GEN-1", "harm": "a wrong total"}]',
                          "## Must-fix\n### GEN-1\n- lens: general-reviewer"))
    done = script("verdict.sh", "1", "--file", str(out), *single, "--usage", "general-reviewer:opus:low:9:9:1")
    assert done.returncode == 2 and "names no version" in done.stderr
    use = ["--usage", "general-reviewer:claude-opus-5-6[1m]:low:9:9:1"]
    assert script("verdict.sh", "1", "--file", str(out), *single, *use).returncode == 1
    log = fx / "comments.json"
    log.write_text(log.read_text().replace("opus-5.6", "opus"))  # a record from before versions were kept
    head = commit(repo, {"src/a.py": "a = 3\n"})
    open_pr(repo, fx)
    out.write_text(output(head))
    done = script("verdict.sh", "1", "--file", str(out), *single, *use)
    assert done.returncode == 0, done.stderr
    body = json.loads(log.read_text())[-1]["body"]
    assert "| 1, single | general-reviewer | Opus | low | 9 | 9 | 1 | 1 | 0 | 0 |" in body
    assert "| 2, single | general-reviewer | Opus 5.6 | low | 9 | 9 | 1 | 0 | 0 | 0 |" in body


def test_counts_reads_findings_per_section_and_lens() -> None:
    text = output("abc1234", body="## Must-fix\n### A\n- lens: x:a (A-1), b and c\n### B\n## Nits\n### C\n- rank: nit\n"
                  "- **Lens**: `a`\n## Pre-existing\n### D\n```\n### E\n- lens: a\n```\n## Dropped\n### F\n- lens: b")
    assert record.counts(text, {"a", "b"}) == {"": [2, 1, 1], "a": [1, 1, 0], "b": [1, 0, 0], "?": [1, 0, 1]}
    odd = "## Must-fix\n### X\n- Lenses: A, b\n### Y\n- lens: correctness (Y-1)\n## Nits\n### Z\n"
    assert record.counts(odd, {"a", "b"}) == {"": [2, 1, 0], "a": [1, 0, 0], "b": [1, 0, 0], "?": [1, 1, 0]}
    assert "| 1, light | no reviewer named |  |  |  |  |  | 1 | 1 | 0 |" in record.rows("1, light", [], {"a"}, record.counts(odd, {"a"}))[0]


def test_verdict_refuses_a_head_the_verifier_did_not_read(gh: tuple[Path, Path], tmp_path: Path) -> None:
    repo, fx = gh
    read = commit(repo, {"src/a.py": "a = 2\n"})
    commit(repo, {"src/a.py": "a = 3\n"})
    open_pr(repo, fx)
    (tmp_path / "out.md").write_text(output(read))
    done = script("verdict.sh", "1", "--file", str(tmp_path / "out.md"),
                  "--reviewers", "correctness-reviewer finding-verifier")
    assert done.returncode == 2 and "review the new commits" in done.stderr


def test_verdict_accepts_a_clean_merge_of_the_default_branch(gh: tuple[Path, Path], tmp_path: Path) -> None:
    repo, fx = gh
    read = commit(repo, {"src/a.py": "a = 2\n"})
    sh(repo, "checkout", "-q", "main")
    commit(repo, {"src/c.py": "c\n"})
    sh(repo, "push", "-q", "origin", "main")
    sh(repo, "checkout", "-q", "work")
    sh(repo, "merge", "-q", "--no-edit", "main")
    open_pr(repo, fx)
    (tmp_path / "out.md").write_text(output(read))
    use = ["--usage", "correctness-reviewer:opus-5.6:medium:1:1:0", "--usage", "finding-verifier:opus-5.6:medium:1:1:0"]
    for extra in (use, []):  # the clean merge's re-record keeps round 1, and no agent ran for it
        done = script("verdict.sh", "1", "--file", str(tmp_path / "out.md"),
                      "--reviewers", "correctness-reviewer finding-verifier", *extra)
        assert done.returncode == 0, done.stderr
    lines = json.loads((fx / "comments.json").read_text())[-1]["body"].split("\n")
    assert re.fullmatch(r"<!-- loadout:review:round kit=\S+ round=1 mustfix=0 nits=0 preexisting=0 "
                        r"lens=correctness-reviewer:opus-5.6:medium:1:1:0 lens=finding-verifier:opus-5.6:medium:1:1:0 -->", lines[2])
    assert "| 1, light | correctness-reviewer | Opus 5.6 | medium | 1 | 1 | 0 | 0 | 0 | 0 |" in lines
    assert any(ln.startswith("- Re-recorded on ") and ln.endswith("no reviewer ran") for ln in lines)


def test_gates_refuse_a_new_head_until_the_last_round_is_recorded(gh: tuple[Path, Path], tmp_path: Path) -> None:
    repo, fx = gh
    first = commit(repo, {"src/a.py": "a = 2\n"})
    open_pr(repo, fx)
    for _ in range(2):  # one head stamped twice is one round
        assert script("gate_stamp.sh", "--", "true").returncode == 0
    commit(repo, {"src/a.py": "a = 3\n"})
    open_pr(repo, fx)
    done = script("gate_stamp.sh", "--", "true")
    assert done.returncode == 2 and f"gates ran on {first[:7]}" in done.stderr
    (tmp_path / "out.md").write_text(output(first, "FAIL", '[{"ids": "COR-1", "harm": "a wrong total"}]', "## Must-fix\n### COR-1"))
    use = ["--reviewers", "correctness-reviewer finding-verifier", "--usage", "correctness-reviewer:none",
           "--usage", "finding-verifier:none"]
    assert script("verdict.sh", "1", "--file", str(tmp_path / "out.md"), *use).returncode == 1
    assert f"sha={first} state=failure" in json.loads((fx / "comments.json").read_text())[-1]["body"]
    assert script("gate_stamp.sh", "--", "true").returncode == 0
    commit(repo, {"src/a.py": "a = 4\n"})
    head = open_pr(repo, fx)
    assert script("gate_stamp.sh", "--unreviewed", "--", "false").returncode == 1  # red counts too: reviewers run beside it
    commit(repo, {"src/a.py": "a = 5\n"})
    open_pr(repo, fx)
    assert "gates ran on " + head[:7] in script("gate_stamp.sh", "--", "true").stderr


def test_a_late_fail_is_checked_against_its_own_commits_plan(gh: tuple[Path, Path], tmp_path: Path) -> None:
    repo, fx = gh
    first = commit(repo, {"src/a.py": "a = 2\n"})
    open_pr(repo, fx)
    assert script("gate_stamp.sh", "--", "true").returncode == 0
    commit(repo, {"secure/f.py": "x\n"})  # the fix raises the tier
    head = open_pr(repo, fx)
    (tmp_path / "out.md").write_text(output(first, "FAIL", '[{"ids": "COR-1", "harm": "a wrong total"}]', "## Must-fix\n### COR-1"))
    use = ["--reviewers", "correctness-reviewer finding-verifier", "--usage", "correctness-reviewer:none",
           "--usage", "finding-verifier:none"]
    assert script("verdict.sh", "1", "--file", str(tmp_path / "out.md"), *use).returncode == 1
    assert f"sha={first} state=failure tier=standard" in json.loads((fx / "comments.json").read_text())[-1]["body"]
    (tmp_path / "out.md").write_text(output(head))
    lenses = "correctness-reviewer guardrail-reviewer control-prober finding-verifier"
    nones = [x for n in lenses.split() for x in ("--usage", f"{n}:none")]
    assert script("verdict.sh", "1", "--file", str(tmp_path / "out.md"), "--reviewers", lenses, *nones).returncode == 0
    done = script("verdict.sh", "1", "--file", str(tmp_path / "out.md"), "--reviewers", lenses)
    assert done.returncode == 2 and "no --usage for control-prober, correctness-reviewer" in done.stderr  # a new round on a reviewed head


def test_gates_on_a_floor_none_change_need_no_review(gh: tuple[Path, Path]) -> None:
    repo, fx = gh
    for text in ("more\n", "again\n"):
        commit(repo, {"README.md": text})
        open_pr(repo, fx)
        assert script("gate_stamp.sh", "--", "true").returncode == 0


def test_a_set_none_records_that_no_reviewer_ran(gh: tuple[Path, Path]) -> None:
    repo, fx = gh
    commit(repo, {"src/a.py": "a = 2\n"})
    head = open_pr(repo, fx)
    done = script("verdict.sh", "1", "--depth", "none", "--reason", "a renamed local variable, nothing else")
    assert done.returncode == 0, done.stderr
    [c] = json.loads((fx / "comments.json").read_text())
    assert f"reviewed={head} depth=none override=none -->" in c["body"]
    assert '- Depth set to none: "a renamed local variable, nothing else"' in c["body"]


def test_a_floor_none_record_says_no_reviewer_ran(gh: tuple[Path, Path]) -> None:
    repo, fx = gh
    commit(repo, {"README.md": "more\n"})
    open_pr(repo, fx)
    assert script("verdict.sh", "1").returncode == 0
    assert json.loads((fx / "comments.json").read_text())[-1]["body"].endswith("- No reviewer ran (floor none)\n")


def test_gates_record_the_heads_result(gh: tuple[Path, Path]) -> None:
    repo, fx = gh
    commit(repo, {"src/a.py": "a = 2\n"})
    head = open_pr(repo, fx)
    assert script("gate_stamp.sh", "--", "false").returncode == 1
    assert script("gate_stamp.sh", "--", "true").returncode == 0
    bodies = [c["body"].split("\n")[1] for c in json.loads((fx / "comments.json").read_text())]
    assert bodies == [f"<!-- loadout" f":gates sha={head} state=failure -->",
                      f"<!-- loadout" f":gates sha={head} state=success -->"]
    assert script("gate_stamp.sh", "--", sys.executable, "-c",
                  "import time\nwhile time.process_time() < 1.5: pass").returncode == 0
    busy = json.loads((fx / "comments.json").read_text())[-1]["body"]
    assert int(re.search(r", (\d+) CPU s$", busy, re.M)[1]) >= 1  # a child's CPU time, the measure trend.py reads


def test_gates_refuse_a_tree_or_head_that_is_not_the_prs(gh: tuple[Path, Path]) -> None:
    repo, fx = gh
    commit(repo, {"src/a.py": "a = 2\n"})
    open_pr(repo, fx)
    (repo / "src/a.py").write_text("dirty\n")
    assert "uncommitted" in script("gate_stamp.sh", "--", "true").stderr
    commit(repo, {})
    assert "push or pull" in script("gate_stamp.sh", "--", "true").stderr


def test_floor_prints_what_the_merge_guard_reads(gh: tuple[Path, Path]) -> None:
    commit(gh[0], {"secure/f.py": "x\n"})
    done = script("plan.py", "floor", "--base", "main", "--head", "HEAD")
    assert done.stdout == "sensitive focused\nkept control-prober,guardrail-reviewer\n"


def test_a_raise_at_light_adds_to_correctness_review(gh: tuple[Path, Path]) -> None:
    p = planned(gh[0], {"src/a.py": "a = 2\n"}, raises=["security"])
    assert p["lenses"] == ["correctness-reviewer", "control-prober"]


def test_a_merged_finding_heading_holds_each_blocking_id() -> None:
    for heading in ("### COR-1, GRD-1", "### COR-1 (merged: GRD-1)"):
        text = output("abc1234", "FAIL", '[{"ids": "COR-1, GRD-1", "harm": "rows drop"}]', heading)
        assert plan.read_output(text)[2][0]["ids"] == "COR-1, GRD-1"
    with pytest.raises(plan.Refused):  # an id must stand whole
        plan.read_output(output("abc1234", "FAIL", '[{"ids": "COR-1", "harm": "rows drop"}]', "### XCOR-1"))


@pytest.mark.parametrize("spec", ["finding-verifier:m:e:many:1:0", "finding-verifier:m:e:inf:1:0"])
def test_a_usage_value_that_is_no_number_refuses(spec: str) -> None:
    with pytest.raises(plan.Refused):
        record.usage([spec], {"finding-verifier"})


def test_kit_update_moves_only_a_clean_clone_of_the_kit_on_main(tmp_path: Path) -> None:
    def update(scripts: Path) -> list:
        code = (f"import sys; sys.path.insert(0, {str(scripts)!r}); import json, plan; "
                "print(json.dumps(plan.kit_update()))")
        return json.loads(subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True).stdout)

    def advance() -> str:
        sh(tmp_path / "other", "pull", "-q", "origin", "main")
        commit(tmp_path / "other", {"b": sh(tmp_path / "other", "rev-parse", "HEAD")})
        sh(tmp_path / "other", "push", "-q", "origin", "HEAD:main")
        return sh(tmp_path / "other", "rev-parse", "HEAD")

    sh(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    sh(tmp_path, "clone", "-q", "origin.git", "kit")
    kit, host = tmp_path / "kit", tmp_path / "host"
    scripts = kit / "skills/review/scripts"
    scripts.mkdir(parents=True)
    (kit / ".claude-plugin").mkdir()
    (kit / ".claude-plugin/marketplace.json").write_text("{}\n")
    for f in ("plan.py", "tiers.py"):
        (scripts / f).write_text((SCRIPTS / f).read_text())
    commit(kit, {"a": "1\n"})
    sh(kit, "push", "-q", "origin", "HEAD:main")
    sh(tmp_path, "clone", "-q", "origin.git", "other")
    sh(tmp_path, "clone", "-q", "kit", "host")
    copy = host / ".claude/skills/review/scripts"
    copy.mkdir(parents=True)
    for f in ("plan.py", "tiers.py"):
        (copy / f).write_text((SCRIPTS / f).read_text())
    commit(host, {"h": "1\n"})
    assert update(scripts) == [False, ""]  # current
    tip = advance()
    assert update(scripts) == [True, ""] and sh(kit, "rev-parse", "HEAD") == tip  # clean main fast-forwards
    new = tmp_path / "other/skills/review/scripts/plan.py"
    sh(tmp_path / "other", "pull", "-q", "origin", "main")
    head = "def main(argv: list[str]) -> int:\n"
    new.write_text(new.read_text().replace(head, head + "    print('NEW', argv)\n    return 0\n"))
    commit(tmp_path / "other", {})
    sh(tmp_path / "other", "push", "-q", "origin", "HEAD:main")
    done = subprocess.run([sys.executable, "-I", str(scripts / "plan.py"), "--pr", "1"], capture_output=True, text=True)
    assert done.stdout == "NEW ['--pr', '1']\n" and done.stderr.count("moved to its main") == 1  # one re-run, new code
    tip = sh(kit, "rev-parse", "HEAD")
    advance()
    (kit / "a").write_text("dirty\n")
    moved, warning = update(scripts)
    assert not moved and str(kit.resolve()) in warning and sh(kit, "rev-parse", "HEAD") == tip  # local edits stay
    sh(kit, "checkout", "-q", "--", "a")
    sh(kit, "checkout", "-q", "-b", "work")
    assert update(scripts)[1] and sh(kit, "rev-parse", "HEAD") == tip  # a branch other than main stays
    sh(host, "remote", "set-url", "origin", str(tmp_path / "origin.git"))  # its main is ahead too
    assert update(copy) == [False, ""]  # a copy inside another repo is never touched
    sh(kit, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    assert update(scripts) == [False, ""]  # offline
