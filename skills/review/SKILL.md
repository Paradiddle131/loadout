---
name: review
description: "Use before any change lands on a default branch, in any repo, attended or unattended: plan the round, stamp the gates, run fresh reviewers, verify their findings, fix, record the verdict, merge."
---

# Review

The author of a change never reviews it. With no subagent tool, stop after the gates: the PR stays unmerged and the brief lists it as unreviewed.
`$R` is this skill's folder. [`templates.md`](templates.md) holds the reviewer brief and the `REVIEW.md` format.

## 1. Plan

- Run `$R/scripts/plan.py --pr <n>`. It prints the tier, the depth, the lenses in order and each lens's effort.
- Changed paths decide the tier, never author or size:
  - **sensitive:** agent instruction files, hooks, CI workflows, `docs/agents/**`, and `REVIEW.md § Sensitive`. Floor: focused.
  - **routine:** prose docs, or `REVIEW.md § Routine`. Floor: none (gates only).
  - **standard:** everything else. Floor: light (one lens).
- Choose the depth the risk needs. To go below the floor, pass `--depth <d> --reason "<what the change touches and why that depth covers it>"`. Below the floor, sensitive paths still keep `guardrail-reviewer` and the lenses `REVIEW.md` names.
- Never ask the owner which depth to use. An epic's `Review: <depth>` line is the default for its items.
- Raise when the change touches what its paths cannot show: `--raise <reason>` adds the lens the reason calls for (table below).
- Pass the same `--depth`, `--reason` and `--raise` to `plan.py` and `verdict.sh` on every round.
- Before the first round, cut the change to its done-when.

## 2. Stamp the gates

- Merge the default branch in, push, and open the PR.
- Run `$R/scripts/gate_stamp.sh -- <the repo's fast gates>`. It runs them on the head and posts the gates record.
- Red goes back to the author. No reviewer starts on red.
- Depth none: go to step 6.

## 3. Find

Start each lens `plan.py` prints as a fresh foreground subagent, on Opus at the effort it prints (set it explicitly).
At focused depth, the first lens runs alone, then the rest with its findings in their brief. Otherwise all start at once.
Give each the brief in `templates.md` and nothing else. Only `claims-auditor` gets the PR body, as material under audit.

| Lens | Planned on | Raise reasons |
|---|---|---|
| [`correctness-reviewer`](../../agents/correctness-reviewer.md) | standard, sensitive | |
| [`claims-auditor`](../../agents/claims-auditor.md) | routine at light, or by `REVIEW.md` | |
| [`guardrail-reviewer`](../../agents/guardrail-reviewer.md) | sensitive | `access`, `spend`, `guardrail` |
| [`leak-hunter`](../../agents/leak-hunter.md) | by `REVIEW.md` | `personal-data` |
| [`control-prober`](../../agents/control-prober.md) | by `REVIEW.md` | `security`, `guardrail-check`, `scorer`, `question-set` |
| [`scope-trimmer`](../../agents/scope-trimmer.md) | a first review at focused or full | `scope` |

## 4. Verify

- Give [`finding-verifier`](../../agents/finding-verifier.md), a fresh subagent, the brief and every lens report.
- It reproduces each finding, drops what it cannot confirm, and ranks the rest `must-fix`, `nit` or `pre-existing`. Its output is the round's verdict.
- Record the verdict now (step 6), a FAIL included, before any fix is pushed.

## 5. Fix, capped

- Fix each must-fix the `Blocking:` line lists. A fix closes every place the same defect occurs.
- Add a test only for a mistake someone could really make that no test catches.
- A wording must-fix is fixed by cutting the claim. Swapping one number or absolute for another is no fix.
- On a sensitive change, a fix round changes only what `Blocking:` lists.
- Nits stay on the review record. Apply a cheap one; never file one as an issue.
- Then gates, plan and review again. `plan.py` narrows a fix round to the new commits and the lenses whose must-fix they answer.
- **Rethink** once when a second round still has a must-fix: a fresh worker, the findings as the invariant, a smaller approach.
- **Park** after the third cycle: label the issue `needs-owner`, comment the open findings, take the next item.

## 6. Record the verdict

- Run `$R/scripts/verdict.sh <pr> --file <verifier output> --reviewers "<every agent that ran, the verifier too>"`.
  It refuses a round that skips a planned lens, a malformed output, or a head with commits nobody reviewed.
- Add `--usage <agent>:<model>:<effort>:<tokens>:<seconds>:<findings>` per agent, from the usage the harness printed (seconds: ms / 1000). Skip one you lack; never wait for it.
- A depth set to none: `$R/scripts/verdict.sh <pr> --depth none --reason "<why>"`.
- A routine change with floor none needs no review record.
- After a clean merge of the default branch, stamp the gates again and rerun `verdict.sh` with the same output.

## 7. Merge

- Merge when both records pass on the PR's head, with the MCP merge tool naming `expectedHeadSha`, or the autopilot's `merge.sh`. Start the merge in a separate command after `verdict.sh` has exited 0.
- The merge guard (`cloud/hooks/merge-guard.py`) checks the records. It refuses a Bash command that mentions a merge or a hook bypass.
- Where the owner keeps the merge (a repo rule, the profile or their word), list the PR as ready.

## 8. File and brief

- Write down each unfixed `pre-existing` or `unverified` finding by `RULES.md`. A parked item's must-fix findings stay in its packet.
- The owner's brief opens with what needs them, in at most three plain lines: the decision, the recommendation and why.
- Then link the sensitive landings, the rounds set below the floor (with the reason), and anything unreviewed.
- A choice that weakens how a guardrail is enforced is a conflict packet on its issue, labelled `needs-owner` (`ways/guardrails.md`).
- Before the owner sees the brief, [`handoff-auditor`](../../agents/handoff-auditor.md) checks it against the record, given the brief's `How you work` block, the handoff, the head and the PR. Fix what it confirms.
