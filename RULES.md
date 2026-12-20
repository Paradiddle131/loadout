# Standing rules

Rules for any repo and machine. Import them from `~/.claude/CLAUDE.md` (`@<clone>/RULES.md`); `cloud/setup.sh` does it on cloud.
A repo's own `CLAUDE.md` or `AGENTS.md` wins where it is more specific. A rule naming a skill applies where the skill is installed.

## Work

- Make small, tested changes. Validate before calling work done, and recheck a fix on the next real output it affects, not its PR. Report what you could not verify.
- Prefer a mature, framework-native solution to a bespoke workaround; offer options when it needs a large refactor.
- Judge a new tool only after reading its docs and examples and meeting its prerequisites; then compare in numbers.
- Missing a tool: install it isolated (`uv tool`, `uvx`, `npx`) or say so. Never pass off a weaker check as the real one.
- Build to the done-when and no further. An extra (a check, an option, a test, a doc claim) goes on the issue as an option, built only after the owner's yes.
- Start a bug fix by reproducing it as its user hits it.
- Fix lint errors and failing or flaky tests you meet, even unrelated ones. A check broken by a harmless edit compares bytes: make it compare behavior; never restore the text.
- Order work by dependency and value; never estimate time.
- Commit in the repo's style (conventional commits by default). Put each sentence of long Markdown on its own line.

## Landing

- Land every change by the `review` skill; never review your own.
- Write PR bodies by the `pr` skill, issues by the `issue` skill.
- Delegate by the `delegating` skill; check the report.
- Start a paid, quota-bound or long measured run by the `experiment-preflight` skill.
- Write down every problem you find but do not fix: an issue if it harmed a real run, else a line on the area's leftovers issue; review nits stay on the PR.
- Checked-in files name no issue, PR, phase or decision id (`cloud/githooks/check-process-ids.py`). Commit messages and PR bodies may.
- A repo says what it does and how to run it, never why its owner built it.

## The owner

- Anything written for the owner opens with what needs them, in at most three plain lines: decision, recommendation, why.
- Before asking the owner, have a fresh subagent read only the ask and restate it; rewrite until clear.
- When work waits on the owner, send one push notification (`PushNotification`) naming the ask and where to answer, then carry on with the rest. Never notify for progress.
- Whoever ends a wait removes its label (`needs-owner`, `blocked: *`) in the same act, swapping in `agent:ready` where work remains. On cloud, session start lists items still waiting: check each.
- When an artifact holds the answer, the reply is a line or two and its link.
- A page for a reader outside the work shows only what they understand at a glance; process ids stay in PRs.
- Catch the owner up after time away with the `debrief` skill.

## Design

- Follow a repo's `DESIGN.md` before any UI change.
- Draw architecture diagrams with the `draw-architecture` skill, unless `DESIGN.md` says otherwise.
- Follow the [ways of working](ways/README.md) where a repo's `CLAUDE.md` opts in.
