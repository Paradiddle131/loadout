# The briefs

Fill the angle-bracketed slots; keep the rest of each brief as it stands.
Each brief is all its agent knows: write it for a peer who never saw this conversation, and cut a slot's line only when it truly has nothing to say.

## Worker brief

```text
You are implementing one item in <repo>: <the goal, one line>.
Why it matters: <the reason, one or two lines>.

The item: <issue link or text>. It is done when: <the issue's done-when, verbatim>.
Build only that, with what the rules below require: an extra (a check, a refusal, an option, a record field, a step only the owner can do, a claim in a doc) goes in your report as an option, never as a commit.

Your workspace: <worktree path>, branch <branch>. Work only there and commit as you go (<the repo's commit style>).
No push, PR or GitHub write, unless this line allows one: <none, or what>.
Report to: <the lead's own reply, or, for a worker on the owner's computer, a comment on <PR link> that the lead watches>.

Read first: <the repo's AGENTS.md / CLAUDE.md, its architecture document, the files the item touches, the skills that apply>.

Rules that bind this item (restated: you see none of the lead's instructions):
- <each guardrail that applies, one line each>

Already established, do not redo: <facts the lead checked, with how>.
Already ruled out, do not retry: <approaches and why each failed>.

Out of scope: <what this item does not change>.
A parallel worker owns <its item> on <its files>: do not edit those.
Do not edit the shared files (<README, architecture document, manifests, registries>): put the lines they need in your report.

Checks to run before you finish: <each command>. Quote each command and its output; "tests pass" is not a result.
A reviewer will attack this hardest on: <the central risk>.
Can it converge: <only for a check meant to catch every way around a rule: what the check reads, and whether every case it must catch shows there; the lead's answer, as the issue body holds it; leave out otherwise>.

Reply with:
1. What you did, file by file.
2. Each check's command and output.
3. Every deviation from this brief, stated as a decision with its reason.
4. The lines the shared files need, verbatim, each with the `file:line` of the code that makes it true.
5. Problems you met and did not fix (out of scope, or in another worker's files), each with where and how to reproduce it.
6. Extras you saw and did not build, each as an option the owner can answer in one line.
7. What you could not verify, and why.
8. Your head commit.
```

## Reviewer brief

The `review` skill holds it ([`../review/templates.md`](../review/templates.md)): the repo, the commit range, the issue and its done-when quoted, the central risk as the lead wrote it, and never the worker's summary.
