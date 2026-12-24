---
name: review
description: "Use before any change lands on a default branch, in any repo, attended or unattended: plan the round, stamp the gates, run fresh reviewers, verify their findings, fix, record the verdict, merge."
---

# Review

The author of a change never reviews it: a fresh reader who runs things finds what green tests miss.
With no subagent tool, stop after the gates and list the PR as unreviewed.
`$R` is this skill's folder. [`templates.md`](templates.md) holds the reviewer brief and the `REVIEW.md` format.

## 1. Plan

- Run `$R/scripts/plan.py --pr <n>`.
- Changed paths decide the tier, never author or size:
  - **sensitive:** agent instruction files, hooks, CI workflows, `docs/agents/**`, and `REVIEW.md § Sensitive`. Floor: focused.
  - **routine:** prose docs, or `REVIEW.md § Routine`. Floor: none (gates only).
  - **standard:** everything else. Floor: light (one lens).
- First judge the size. **Very small** (few lines, one purpose, cheap to undo): `--depth single --reason "<why>"`. One [`general-reviewer`](../../agents/general-reviewer.md) replaces every lens and the verifier. Paths with lenses in `REVIEW.md` refuse it.
- Otherwise choose the depth the risk needs. Below the floor, pass `--depth <d> --reason "<what the change touches, and why that covers it>"`; sensitive paths still keep `guardrail-reviewer` and the lenses `REVIEW.md` names.
- Never ask the owner for a depth. An epic's `Review: <depth>` line is its items' default.
- When the change touches what its paths cannot show, `--raise <reason>` adds the lens for it (table below).
- Pass `plan.py` and `verdict.sh` the same `--depth`, `--reason` and `--raise` each round.
- Before the first round, cut the change to its done-when.

## 2. Stamp the gates

- Merge the default branch in, run the repo's quick checks, push, and open the PR.
- Start in the background, with step 3 beside it: `$R/scripts/gate_stamp.sh -- <the repo's fast gates>`. It posts the head's gates record.
  Where CI runs every gate, pass `$R/scripts/ci_wait.py` as the command.
  An earlier gated head with no review record refuses it: record that round, or pass `--unreviewed` if none ran or finished on it, and say so on the PR.
- Red: finish the round, then fix the gates and its must-fix in one push.
- Depth none: wait for green, then step 6.

## 3. Find

Start every lens `plan.py` prints at once, each a fresh foreground subagent on Opus at low effort (set it explicitly).
Give each only the brief in `templates.md`. Only `claims-auditor` gets the PR body, as material under audit.

| Lens | Planned on | Raise reasons |
|---|---|---|
| [`correctness-reviewer`](../../agents/correctness-reviewer.md) | standard, sensitive | |
| [`claims-auditor`](../../agents/claims-auditor.md) | routine at light, or by `REVIEW.md` | |
| [`guardrail-reviewer`](../../agents/guardrail-reviewer.md) | sensitive | `access`, `spend`, `guardrail` |
| [`leak-hunter`](../../agents/leak-hunter.md) | by `REVIEW.md` | `personal-data` |
| [`control-prober`](../../agents/control-prober.md) | by `REVIEW.md`, once per path | `security`, `guardrail-check`, `scorer`, `question-set` |
| [`scope-trimmer`](../../agents/scope-trimmer.md) | a first review at focused or full | `scope` |

## 4. Verify

- Give [`finding-verifier`](../../agents/finding-verifier.md), a fresh subagent, the brief and every lens report.
- Its output is the round's verdict; at depth single, `general-reviewer`'s is.
- Record the verdict now (step 6), a FAIL too, before pushing any fix.

## 5. Fix, capped

- Fix each must-fix the `Blocking:` line lists. A fix closes every place the defect occurs.
- Add tests only for likely mistakes no test catches.
- Fix a wording must-fix by cutting the claim, not by swapping the number.
- On a sensitive change, a fix round changes only what `Blocking:` lists.
- Nits stay on the review record, never as an issue. Off the sensitive tier, apply a cheap one.
- Then gates, plan and review again. `plan.py` narrows a fix round to the new commits and the lenses whose must-fix they answer. A fix that adds a control: `--raise guardrail-check`.
- **Rethink** once when a second round still has a must-fix: a fresh worker, the findings, a smaller approach.
- **Park** after the third cycle: label the issue `needs-owner`, comment the open findings, take the next item.

## 6. Record the verdict

- Run `$R/scripts/verdict.sh <pr> --file <verifier output> --reviewers "<every agent that ran, the verifier too>"`.
  It refuses a round that skips a planned lens, a malformed output, or a head with commits nobody reviewed.
- Add `--usage <agent>:<model>:<effort>:<tokens>:<seconds>:<findings>` for every agent, from its result's usage (seconds: ms / 1000), or `<agent>:none`. Its `Model:` line gives model and version (`opus-5.6`).
- A depth set to none: `$R/scripts/verdict.sh <pr> --depth none --reason "<why>"`.
- A routine change with floor none needs no review record.
- After a clean merge of the default branch, stamp the gates again and rerun `verdict.sh` with the same output. If it asks for a lens only an earlier round ran, name it and say so on the PR.

## 7. Merge

- Merge when both records pass on the PR's head, with the autopilot's `merge.sh`, or a GitHub MCP merge tool naming `expectedHeadSha`. Start it as its own command, once `verdict.sh` exits 0.
- Where the owner keeps the merge (by rule, profile or word), list the PR as ready.

## 8. File and brief

- Write down each unfixed `pre-existing` or `unverified` finding (`RULES.md`).
- Open the owner's brief with what needs them, then link sensitive landings, rounds below the floor and unreviewed PRs.
- A choice that weakens how a guardrail is enforced is a conflict packet on its issue, labelled `needs-owner` (`ways/guardrails.md`).
- Before the owner sees the brief, [`handoff-auditor`](../../agents/handoff-auditor.md) checks it against the record, given the brief's `How you work` block, the handoff, the head and the PR; fix what it confirms.
