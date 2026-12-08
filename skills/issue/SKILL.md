---
name: issue
description: "Use when filing or editing a GitHub issue, or saving a session's plan, analysis or visual onto one, in any repo."
---

An issue is read by whoever picks up the work later.
Put on one screen, in order: what is wrong or wanted, the proof, when it is done.
Everything else goes under `<details>`.

````markdown
<One or two sentences: what is wrong or wanted.>

## Evidence

- <the symptom as a run: command and output, `path:line`, or what the screen shows>
- **Suspected cause:** <one line, or "unknown">

## Done when

- <a checkable result: a command, a test, an observable outcome>

## Needs you

<Optional: one plain sentence per decision only the owner can make. No such item, no section.>

<details>
<summary>Context, reasoning, notes</summary>

<repro, options tried, links, unknowns>

</details>
````

## Rules

- **One screen:** about 15 lines outside `<details>`, one line per bullet.
- **Title is the ask:** imperative and specific.
- **Evidence is runs,** not adjectives.
- **Done when is checkable:** a reader can tell done from not-done.
- **Needs you holds only a real decision.** Never a no-op line.
- **Search open issues first.** Comment on a match instead of filing a twin.
- **A repo's issue template or labels win.**
- **Edit by rewriting** into this shape. Do not append.
- **Mark rewrites.** A rewritten state record ends with `Edited <UTC from date -u +%FT%H:%MZ>: <what changed and why>`. Never remove that line.
  If secret data was removed, say only that. Ask the owner to delete the old revision and rotate the secret.
- **File every issue under an epic** where the queue is epic sub-issues, even from attended sessions.
  Use `file_issue.sh --epic <n>` (the `autopilot` skill's).
- **A new epic's body** holds `Review: <depth>` (`none`, `light`, `focused` or `full`) and a few words why.

## Artifacts

Keep at most three artifacts the next person would otherwise redo.
Types: `plan`, `generic` (Markdown), `embedded_html`, `link`.

- Leave behind scratch files, full logs, regenerable files, and anything secret or private. Quote the key log line instead.
- Names cannot contain `:` or `/`; GitHub returns 422.
- HTML artifacts are self-contained: inline CSS, `data:` images, no scripts or external requests.
- Update with PATCH to the artifact's number. Do not duplicate it.
- Keep them concise. The body links one only when it relies on it.

```bash
A=repos/<owner>/<repo>/issues/<n>/artifacts
gh api -X POST $A -f type=plan -f name="Plan - <what>" -F body=@plan.md   # -F reads the file; -f would post the path
gh api -X PATCH $A/<artifact_number> -F body=@plan.md
```

Artifacts are in public preview. When the endpoint refuses, put the Markdown in a comment under `<details>` and say so.
