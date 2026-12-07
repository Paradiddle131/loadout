---
name: test-purge
description: "Use when a repo's test suite is too slow, too flaky or too big for its signal and the owner wants tests cut: measure, protect what must stay, fan out cheap workers over disjoint files, integrate and prove the suite is faster and still green."
---

# Test purge

Cut every test that gives no clear signal, keep one clear test per real behaviour, and prove the result.
[`BRIEF.md`](BRIEF.md) is the worker brief, with the cut categories.

## 1. Measure

- Count the cases: `pytest --collect-only -q`, per file.
- Run the whole suite once, as the repo's gate runs it, with `--durations=0 --junitxml=<scratch>/base.xml`, and note its wall time and failures.
- Done when the case count, the line count of the test tree, the wall time and the failing tests are written down.

## 2. Protect

- List every test the repo names outside its test tree, as two files: the protected names (`git grep -ohE 'tests/[A-Za-z0-9_/]+\.py::\w+' -- ':!tests'`) and the citing lines, whole (`git grep -nE 'tests/[A-Za-z0-9_/]+\.py' -- ':!tests'`), from control catalogues, guardrail lines, Makefile targets and docs.
- A `path::name` entry stays under that name, untouched.
- A file a citing line names stays as a file, with a case for every behaviour that line names (a guardrail line listing several cases keeps each of them, whatever category the rows fall in).
- Live or opt-in tests the default run deselects stay: they cost the gate nothing.
- Done when both lists are files the workers can read.

## 3. Fan out

- Move the local default branch to the remote tip first: a worktree starts from the local branch, and a stale one makes every merge conflict.
- Split the test files into disjoint batches of similar size (lines plus collected cases), one worker per batch, each in its own worktree, all started in one message.
- Brief each from [`BRIEF.md`](BRIEF.md), filled with the two lists and its batch; a cheap model serves when the owner asks for one, since every cut is checked in step 4.
- Workers edit only their files, leave shared helpers alone, run their files' tests, lint and types, commit, and report each cut with its category.
- Done when every worker has reported a commit.

## 4. Integrate and check

- Merge each worker branch; their files are disjoint, so a conflict means a worker strayed.
- Check every protected `path::name` still exists, and that each line citing a test file still holds of what is left (a worker trimming a matrix can drop the very case a guardrail line names); put such a case back.
- Run the repo's full gate (lint, types, tests) on the merged result: fewer tests in a process can expose an order-dependent test; fix it rather than cut it.
- Read a sample of each worker's cuts against its report: a cut of real product behaviour goes back in.
- Fix what the merge broke (a helper or import another file used) in the main loop.
- Done when the gate is green, every protected test exists, and the sample holds.

## 5. Report

- Rerun step 1 on the result: cases, lines, wall time and failures, before and after.
- The PR body and a page for the owner show the categories cut with counts and an example of each, what stayed and why, and the before and after numbers.
- A real bug a worker reported, or a test that was failing before the purge, is filed as an issue, never silently deleted.
