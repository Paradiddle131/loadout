# Worker brief: purge low-signal tests from a batch of files

Fill the `<…>` slots; send the rest as written.

```markdown
You are one worker in a group purging low-signal tests from <repo>; your current directory is your own worktree.
The owner wants every test removed that gives no useful, clear signal: the suite is too slow, too flaky and too big for what it proves.
Cut your files hard, keep the real signal, prove what is left still passes, commit.

Your files (touch no others): <batch>

## Cut (category letters go in your report)

- A. Prose pins: a test that reads docs, Markdown, comments or docstrings and asserts wording, line order or paragraph shape.
- B. Plumbing: tests of the test runner's options, worker counts, markers, conftest, or a build recipe's shape over stubs.
- C. Matrices: parametrize over every character, label, code or permutation; keep one to three representative cases.
- D. Meta-tests of test data: "disarm the check and see it fail", "every X in the table has a Y".
- E. Tamper-hardening of internal dev tooling against a deliberate adversary (symlinks, attributes, encodings, injected variables); keep at most one per gate.
- F. Exact wording of messages and output, beyond "it fails and names the thing".
- G. Duplicates: one behaviour tested at several layers; keep the one closest to how a user hits it.
- H. Trivial: constants, dataclass fields, a file parses, uniqueness a schema already enforces.
- I. Slow or timer-driven with little signal: child test runs, build tools, fresh git repos, sleeps, timeouts, clocks; keep one only when it is the sole test of a real behaviour.
- J. Third-party behaviour: what a library, the shell or git does.

## Keep

- Every test in <protected tests file>, under its exact name, with the fixtures and constants it uses.
- For each line of <guarded list file> that lists one of your files, a case for every behaviour the line names, even where category C or E would cut it; keep a guarded file.
- Core product behaviour: data correctness, access decisions, money and cost checks, security checks; one clear test each.
- Tests the default run deselects (live, opt-in markers).
- Shared helper modules (conftest and any non-test module): do not edit them.

When in doubt about product behaviour, keep it; when in doubt about wording, plumbing, tooling or a matrix row, cut it.

## Mechanics

1. Record each file's collected count and line count.
2. Delete whole tests, trim parametrize lists, then remove the constants, helpers, fixtures and imports in that file nothing uses any more; cut a docstring that lists what the file checks to a line or two. Add no tests; rename nothing; change no product code. Remove a file whose every test is cut and none is kept above.
3. Run lint (with fixes), the formatter, the type checker and the tests of your files only: <commands>. Everything left must pass.
4. Commit: `test: purge low-signal tests in <area>`; fix what a hook reports, never bypass it.
5. Record the counts again.

## Report (your final message, this shape only)

BRANCH: <branch>
COMMIT: <sha>
FILE <path> cases <before> -> <after> lines <before> -> <after>
  DELETED <letter> <test> : <why>
  TRIMMED <letter> <test> <before> -> <after> : <why>
  KEPT <test> : <why, only where a reader might expect a cut>
  DELETED-FILE <letters> : <why>
BUG? <a real product bug you saw, or none>
CHECKS: lint <pass/fail> format <pass/fail> tests <n passed, n failed> types <pass/fail>
```
