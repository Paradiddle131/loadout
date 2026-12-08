# The brief

Fill the slots. Cut a line only if it has nothing to say. The worker starts cold.

```text
You implement one item in <repo>: <goal>. It matters because <reason>.

Item: <issue link>. Done when: <done-when, verbatim>.
Build only that. Any extra goes in your report as an option, never a commit.

Workspace: <worktree path>, branch <branch>. Work only there. Commit as you go (<commit style>).
No push, PR or GitHub write unless this allows it: <none, or what>.
Report to: <the lead, or a comment on <PR link> for an owner-computer worker>.

Read first: <AGENTS.md or CLAUDE.md, architecture document, touched files, applicable skills>.
Rules that bind this item:
- <each guardrail, one line each>
Already established, do not redo: <facts, with how the lead checked them>.
Already ruled out, do not retry: <approaches, and why each failed>.
Out of scope: <what this item does not change>.
Do not edit shared files (<README, architecture document, manifests, registries>) or another worker's files. Put needed lines in your report.

Checks before you finish: <each command>. Quote each command and its output.
A reviewer will attack this hardest on: <central risk>.
<Only for a check that must catch every way around a rule: what it reads, and whether every case shows there.>

Reply with:
1. What you did, file by file.
2. Each check's command and output.
3. Each deviation, with its reason.
4. Shared-file lines, verbatim, each with its file:line.
5. Problems met and not fixed, with how to reproduce them.
6. Extras not built, as one-line options.
7. What you could not verify, and why.
8. Your head commit.
```

## Reviewer

The `review` skill's template holds the reviewer brief ([`../review/templates.md`](../review/templates.md)).
Give the commit range, the issue and your central risk. Never the worker's summary.
