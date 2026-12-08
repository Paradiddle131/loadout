---
name: delegating
description: "Use when a session is about to hand work to a subagent, or is leading several."
---

A subagent is fresh eyes and parallel hands. It sees none of the conversation.
Its report is a claim, never an approval, until checked.
The repo's own instructions win where they differ.

## When to delegate

- Delegate every review.
- Keep in the main loop: a few tool calls, one coupled change, anything a search answers.
- Build a lone item yourself if your model and effort match the workers'.
- Delegate an item's build when it runs beside another item, or your model or effort differs.
- Write the done-when on the issue before your first commit.
- A check meant to catch every way around a rule must see every case. If it cannot, redesign it.
  Scoping it down needs a `needs-owner` conflict packet (`ways/guardrails.md`).
- Run workers in parallel only on items that touch different files.

## Lead's job

- Plan, brief, integrate and judge. Do not write a delegated item's code.
- You own the shared files: README, architecture document, manifests, registries.
  Workers report their lines. You check each against the code, then write it.

## Briefing and isolation

- Write each brief from [BRIEF.md](BRIEF.md). Restate every rule that binds the item.
- One worktree and one branch per item: `isolation: worktree` where offered, else `git worktree add -b <branch>`.
- The worker commits as it goes. Push its branch on return, then merge it into the PR branch.
- Remove each worktree once its branch is merged or parked.

## Worker on the owner's computer

Owner-machine work goes to a session on a bridge environment.

- Start it with `create_session` on that environment (`list_environments`, kind `bridge`). Never use `request_computer_folder`.
- On a `content_digest` refusal, say in one line what to approve. After approval, call `confirm_repository_trust` and retry once.
- The opening prompt holds the task and report step, and says the owner asked for both.
- The worker reports by PR comment, which you watch with `subscribe_pr_activity`. Reach it with `send_message`.
- Put a sensitive step last; the worker stops at a refusal and the owner runs it.
- The comment is public: restate the redaction rules.

## Model and effort

Set `model` and `effort` on every delegation and in every agent definition.

- Workers and reviewers run on Opus.
- Effort is high for a sensitive item, medium otherwise.
- Raise neither by default. Raise only with a reason in the brief.
- No effort parameter on the call? Use an agent definition that sets it.

## Reports, fix rounds, integration

- Run the repo's gates yourself on the merged result.
- Before integrating, cut extras from the branch. Put each on the issue as a one-line option.
- Resolve mechanical conflicts yourself. Send conflicts in worker code back to the worker.
- A fix round goes to the same worker with findings verbatim, or a fresh worker with the brief plus findings.
- The fix brief restates the `review` fix rule: close the finding's whole class. A claim's fix says less.
- On a sensitive change, the fix round changes only the `Blocking:` lines.
- After three review-and-fix cycles, stop. Rethink once, or park with `needs-owner`.

## Review and handoff

- The `review` tier rule picks each item's review.
- Give a reviewer the commit range, the issue and your central risk. Never the worker's summary.
- Say which review each item got, and which checks you re-ran.
- The `handoff-auditor` agent checks the handoff.
