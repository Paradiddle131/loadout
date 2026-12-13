---
name: purge
description: "Use when the owner asks to purge, prune or cut redundancy or bloat in a repo: tests, docs, comments, config or checks."
---

# Purge

Ask of each thing: who would notice if it were gone, and how?

## Before cutting

- Measure every tracked file, data files' free text too. A few files usually hold most of the cost: start there.
- Set a target and round budget first.
- List each sentence that says something is tested or enforced, with its proof. Cut a proof only with its sentence. Shortened claims drift toward claiming more: have a fresh reader check them against the code.
- Run ungated tests (live, real data) before and after: they rot unseen.

## What to keep

- Guards on personal data, spend and access. Cut other refusals only with the owner's yes.
- Tests born of a real failure; the commit that added one shows it.
- Guarded files whole. Restoring cuts one by one never converges.
- Measurements and records written out: name their readers, the owner included. Cut checks on values, never the output; keep or add a test that it is still emitted.

## Where bloat pools

- Parametrized matrices, tests of wording, docstrings that restate code, docs that keep history.
- Gates that refuse every imagined bypass.
- Cases that each rerun a slow tool: let them share one run and edit its output.

## How to cut

- Rewrite a mostly-sediment document from scratch, from facts in the code.
- Give workers disjoint files and the promise list. Read a sample of each worker's cuts; check the tree, not their reports.
- Cutting prose in code: compare syntax trees with docstrings stripped. A check that breaks compares bytes: replace it with one of behavior, never restore the text.
- Prove a cut test is covered: break what it checked; another test must fail.

## After

- Guard the result with budgets that only go down (`bin/check-word-budgets`, `--tighten` after each batch): words per document, comment words per 100 code lines. Cap each entry of a growing list in a test.
- Gate ungated tests where their data is, and fail the gate on a skip.
- Report before and after, and a "lost on purpose" list the owner can veto.
- After each later batch of merges, run [`scripts/trend.py`](scripts/trend.py) (`--prs` where gh reaches the repo).
