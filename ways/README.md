# Ways of working

How a repo worked on by agents keeps its documents few and current.
A repo adopts these with one line in its `CLAUDE.md`, where `<owner>/<collection>` is the GitHub repo holding your copy of this collection:

```markdown
Ways of working: [ways](https://github.com/<owner>/<collection>/tree/main/ways) (on cloud, the `ways/` folder of the clone `~/.claude/CLAUDE.md` names); this file wins where it is more specific.
```

## What lives where

- **git** holds what the next person must read before changing code: agent instructions, the README, one architecture document, tests. Each describes the system as it is now and is rewritten in place, never appended to.
- **GitHub** holds what is read once or grows: plans, roadmaps, progress, decisions, handoffs, run evidence. No plan, ledger, lessons, changelog or decision-record file in the tree.
- The record of a change is its PR body (the `pr` skill). A session's lasting outputs are artifacts on its issue (the `issue` skill).
- A module docstring says what the module is for and how to use it. A docstring or comment adds only what the code cannot show: a contract, a trap, a reason. Never history.
- To find why: the architecture document, then `git log -S '<phrase>'` or `git blame`.

## The minimal file set

- `CLAUDE.md` (or `AGENTS.md` with a one-line `CLAUDE.md`): the invariants and a short `## Guardrails` section ([`guardrails.md`](guardrails.md)).
- `README.md`: what it is and how to run it.
- One architecture document: the current design, and each major choice with its reason and the rejected option, in a sentence or two.
- `DESIGN.md`, only for a repo with a UI.
Any other document must earn its place. Each standing document fits about two screens.

## Tracker

- The roadmap is epics with sub-issues; `Blocked by` names what must land first. Progress is issue state.
- Attach a sub-issue by its `id`, not its number (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`).
- A decision is a fork with real alternatives, weighed on its issue with costs and a recommendation. A choice only the owner can make goes there as a packet first.
- A PR that changes behaviour a doc line describes amends or deletes that line in the same diff.

## References and portability

- Checked-in files cite no issue, PR, phase or decision id: they say the behaviour and its reason in words. Commit messages and PR bodies cite freely. `cloud/githooks/check-process-ids.py` refuses an added one.
- A reusable document (a skill, a way, a template) names roles, not instances: `<owner>`, `<repo>`, derived at run time from `git remote get-url origin`. Examples are invented (`example-owner/example-repo`).
- Dates, measurements and the repo something was learned on go in the PR body, not the document. `bin/check-generic.sh` and `cloud/githooks/check-portable.sh` refuse an owner login, a sibling repo, a date or an issue number.

## Practices

- [`review.md`](review.md): before any change lands on a default branch.
- [`guardrails.md`](guardrails.md): writing an owner's standing constraints, or when evidence conflicts with one.
- Skills: `pr`, `issue`, `delegating`, and `autopilot` for unattended cloud runs.
