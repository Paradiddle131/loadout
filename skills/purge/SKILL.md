---
name: purge
description: "Use when the owner asks to purge, prune or cut redundancy or bloat in a repo: tests, docs, comments, config or checks."
---

# Purge

Ask of each thing: who would notice if it were gone, and how?

- Measure per file first, over every tracked file: free text in data files (catalogues, descriptions) grows too. A few files usually hold most of the cost.
- Before cutting, list every sentence that says something is tested or enforced, with its proof. Cut a proof only together with its sentence. Shortened claims drift toward claiming more: have a fresh reader check them against the code.
- Never cut a guard, a check that refuses something, unless the owner accepts losing checks. Even then keep those protecting personal data, spend or access.
- Keep tests born of a real failure; the commit that added one shows it.
- Bloat pools in parametrized matrices, tests of wording, docstrings that restate code, docs that keep history, and gates that refuse every imagined bypass.
- Cases that each rerun a slow tool can share one run and edit its output.
- Rewrite a mostly-sediment document from scratch.
- Give workers disjoint files and the promise list. Read a sample of each worker's cuts.
- When cutting prose in code, prove nothing else changed: compare the syntax tree with docstrings and comments stripped. A check this breaks compares bytes: replace it with one of behavior, never restore the text.
- Run ungated tests (live, real data) before and after: they rot unseen. Gate them where their data is, and fail the gate on a skip.
- Prove a cut test is covered: break what it checked and watch another test fail.
- Restoring cuts one by one does not converge. Keep guarded files whole from the start.
- Guard the result: list each purged document in a word budget that only goes down (`bin/check-word-budgets`). For a list that grows by entries, cap each entry in a test instead; a file budget blocks the next entry.
- Report before and after, and a "lost on purpose" list the owner can veto.
