# Standing rules

Rules for an agent working in any repo, on any machine.
Import them from your user-level instructions (`@<clone>/RULES.md` in `~/.claude/CLAUDE.md`, or paste them into `AGENTS.md`); `cloud/setup.sh` does it on Claude Code on the web.
A repo's own `CLAUDE.md` or `AGENTS.md` wins where it is more specific.
A rule that names a skill applies where that skill is installed.
Every rule here acts inside the repo being worked on; the one rule that writes to this collection's own repo is in [`FEEDBACK.md`](FEEDBACK.md), imported beside this file only where it is wanted.

- Make small, typed, testable changes, and validate them before calling the work done; report outcomes faithfully, including what you could not verify. (text only)
- Prefer a mature, framework-native solution to a bespoke workaround; when the better path is a larger refactor, lay out the options with a recommendation instead of choosing the workaround silently. (text only)
- When a tool is missing, install it in an isolated way (`uv tool`, `uvx`, `npx`) or state the gap; never pass off a weaker check as the real one. (text only)
- Land every change by [`ways/review.md`](ways/review.md) (the `review` skill): a tier its changed paths set, fresh reviewers who verify by running things at a depth the lead judges without waiting on the owner, and a gates record and, where the depth floor of its paths is above none, a review verdict on its head commit before it merges; the author never reviews its own change. Enforced in part: `skills/review/scripts/verdict.sh` refuses a record whose round misses its planned lenses or depth, and on cloud `cloud/hooks/merge-guard.py` refuses a merge without the records; the author not reviewing its own change is text only.
- Hand work to a subagent by the `delegating` skill: a full brief, its own worktree, model and effort set explicitly, and its report checked, never trusted. (text only)
- Start or resume a paid, quota-bound or long measured pass by the `experiment-preflight` skill. Enforced in part by `skills/experiment-preflight/scripts/budget_guard.py`, which stops a pass at its run, cost or infrastructure-failure limit; starting through the skill is text only.
- Write down every problem you find but do not fix: a GitHub issue in the `issue` skill's shape, with the session's durable plan, analysis or visual as an artifact on it; a review's nits are the exception, and stay on its PR's review record, and a parked item's must-fix findings stay in its packet. (text only)
- Name work for what it does, never by a process id: no phase or milestone numbers, issue or PR numbers, or decision ids in anything checked in (code, comments, test names, documentation, file names); commit messages, PR titles and PR bodies cite issues and PRs freely ([`ways/finished.md § References`](ways/finished.md#references)). Enforced on added lines at commit time by `cloud/githooks/check-process-ids.py`, where `cloud/githooks/pre-commit` or this repo's `.githooks/pre-commit` runs it; elsewhere text only.
- Order work by dependency and value; never estimate its time or effort. (text only)
- A repo says what it does and how to run it; the owner's purpose for it, their employer and what prompted it stay out of it. (text only)
- Fix the lint errors, test failures and flaky tests you meet, even when they are unrelated. (text only)
- Start a bug fix by reproducing the bug as close to how its user would hit it as the environment allows. (text only)
- A report, page or deck for a reader outside the work shows only what that reader understands at a glance: process metadata (hashes, version lineage, issue and PR numbers, file names, run bookkeeping) stays in the commits, PRs and issues, and every term the page shows gets a tooltip or a glossary line. (text only)
- Anything written for the owner spends its space on what needs them, what went wrong and what could improve; what went as expected gets a short line or none, and detail only once it goes wrong; a `sensitive`-tier merge, a merge or PR no reviewer read, and any change to how a guardrail is enforced always get their line. (text only)
- When work waits on something only the owner can give (a decision or conflict packet, a parked review, a question asked in chat, a `needs-owner` label), send one push notification at that moment (the `PushNotification` tool; fetch it with `ToolSearch` where it is deferred): what is needed and where to answer, in one line; where the tool is missing or answers that it sent nothing, put the ask first in the reply or handoff and say that push is off (the `agentPushNotifEnabled` setting turns it on); then carry on with work that does not wait. Never notify for progress, or for finished work that needs nothing from them. (text only)
- When an artifact carries the answer, the chat reply is a line or two and its link; an issue or PR cited there is named by what it holds, in plain English, since those are written for agents. (text only)
- When the owner comes back to work agents did while they were away, catch them up by the `debrief` skill. (text only)
- In a repo with a UI, follow its `DESIGN.md` (repo root, then `docs/design/`) before any UI change. (text only)
- Draw an architecture or system diagram with the `draw-architecture` skill, unless the repo's `DESIGN.md` asks for another style. (text only)
- Write PR bodies with the `pr` skill; a repo's own template only renames its sections. (text only)
- Commit in the repo's message style (conventional commits by default). (text only)
- Put each sentence of long Markdown on its own line. (text only)
- Follow the [ways of working](ways/README.md) in a repo whose `CLAUDE.md` opts in. (text only)
