---
name: pr
description: "Use when writing or editing a PR body, in any repo."
license: MIT
metadata:
  credits: "The Summary section's menu of visuals comes from Dex Horthy's show-me skill (HumanLayer, MIT); see CREDITS.md."
  upstream: https://github.com/humanlayer/skills
  upstream-path: plugins/show-me/skills/show-me
  upstream-commit: bba9d13ab34f0a87f1cc33df4dd196372393ddfc
---

A PR body is read by someone deciding whether to merge.
Put on one screen, in order: what changes, the proof, what they must do.
Everything else goes under `<details>`.

````markdown
<One or two sentences: what changes for the reader. Closes #n.>

## Summary

<the smallest visual that shows the change>

## Evidence

- **Before:** <the failing run, output or screenshot>
- **After:** <the passing run, output or screenshot>

## Needs you

<Optional: one plain sentence per owner action or decision. No such item, no section.>

<details>
<summary>Prompt for your local agent</summary>

```text
<only for work on the owner's machine: a copy-paste prompt>
```

</details>

<details>
<summary>Decisions, verification, notes</summary>

<decisions and why, full verification, what was not verified>

</details>
````

## Rules

- **One screen:** about 25 lines outside `<details>`, one line per bullet.
- **Needs you holds only real items:** an owner action or decision. Never a no-op line.
- **One plain sentence per item.** Keep commands out of it.
- **Owner-machine work gets a prompt** that stands alone: repo, branch, steps, what done looks like.
  Ask for a report only if this PR waits on it.
- **One-way door:** a change that is hard to undo gets `**One-way door:** <why>` under Needs you.
- **Stacked PRs** target the PR below. The first line names which PR merges first. Retarget to `main` after it merges.
- **Required sections** stay one-line bullets outside `<details>`. Reasoning goes inside.
- **Details** hold decisions, rejected options, full verification, and what was not verified.
  Leave a blank line after `</summary>`.
- **Session outputs** go on the issue as artifacts (the `issue` skill). Link them at most.
- Skip preambles. Use the repo's glossary or architecture terms.
- Editing a body: rewrite it into this shape. Do not append.

## Summary

Use the smallest visual that makes the point: pseudocode for logic, a call tree for control flow, a tree for structure, Mermaid for interaction, or a `diff` when the surrounding shape exists.
Show a whole block only when most of it is new, or when order matters.

## Evidence

Show a before and an after.

- **Runs, not adjectives:** the command and its counts, such as `make check: exit 0; 199 passed`. Use a screenshot for a visual change.
- Show the test that fails before and passes after, as pseudocode if the code is long.
- **Visual change:** crop the changed region, same view, theme and scale. Link the full file.
- **Images** go under `.pr-images/<pr>/` on the PR branch, and the next commit removes them.
  Link by the first commit's SHA: `blob/<sha>/<path>?raw=true`.
- **Public repo:** never host a private repo's content in a commit, image or link.
