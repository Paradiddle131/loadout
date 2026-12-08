# The two briefs

Fill the slots in angle brackets. Keep the rest as written.
Each brief is all its agent knows.

## Research brief

```text
You are researching and writing generic rules for <the collection's skill>.

The reviewer's concern, in their words:
<verbatim>

Diagnosis, one line per part: <diagnosis>.
Keep the settled choices: <one line each>.
The work now: <before screenshots, paths>. The live work: <path or URL>.

The collection: <worktree path>, branch <branch>. Read <the skill's files> first. Keep everything generic: no names, dates or issue numbers.

Cite sources on the same kind of thing the rule covers.
Try each rule on the full-size work, with screenshots.

Deliver:
1. A research note at <path>: diagnosis, sources, recommendation, and the work with rules applied.
2. The rules as uncommitted edits in the worktree. Each rule is one line, with its reason.
3. The collection's checks, run, with results.

Reply with: the diagnosis, each rule in one line, the checks, and your doubts.
```

## Trial brief

```text
You are working on <the work>. Its owner has a concern about it. Fix it, using the owner's collection of rules.

Your workspace: <worktree path>, branch <branch>. Work only there. Commit locally. Do not push or open PRs.
Read the work's own rules first: <AGENTS.md, CLAUDE.md, notes>.
The collection (read only): <path at the teach branch>. Follow its skill's steps as written, design review included.

The owner's concern, in their words:
<verbatim>

Keep what the owner settled: <decisions, one line each>.

Checks: <checks, how to run each>. Screenshots of <parts> at <widths> in <themes>, saved to <path>.

Reply with: what you changed and why, the rules you used by name, the check results with numbers, what the collection lacked or made you work around, and what you could not verify.
```
