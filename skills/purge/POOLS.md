# Pools

Where agents were seen to pile up redundancy: each line is a place, its tell, and after **Keep** what separates a keeper.
A pool is a place to look harder, never a licence to cut: every candidate still answers the purge's question (who would notice if this were gone, and how?).

## Tests

- Matrices: parametrized rows that all take the same path through the code. **Keep** a row that reaches its own entry (a list item, a regex alternative, a branch of its own).
- Tests of the tests' own tables and helpers ("every row has a field", "disarm the check and watch it fail"). **Keep** the check that a list is complete where a promise says it is.
- Wording pins: a test that asserts the words of a doc, a comment or a message. **Keep** a pin on wording an agent follows where no code refuses; the only test that triggers a refusal stays, its assertion loosened to "it refuses and names the thing".
- One behaviour tested at several layers. **Keep** the test through the real caller with its defaults.
- Dev plumbing: tests of the runner, the build recipe, markers and worker counts. **Keep** a recipe step that performs or gates a guardrail.
- Trivia: constants, fields, "the file parses". **Keep** a cap, region, allowlist or required field a promise names.
- Slow or timed tests: child test runs, fresh repositories, sleeps, timeouts; measure first, since a few files usually hold most of the run time. **Keep** the sole test of a real behaviour.
- Tests of what a library, the shell or git does. **Keep** a test of how the repo calls it.
- Hardening of the repo's own tooling against a deliberate cheat (symlinks, encodings, injected variables). The guard stays: say what the repo's stage suggests, and list cutting the guard, its tests and its claim together as an option for the owner.

## Prose

- Module docstrings that restate the code as a spec; lists of limits, "not checked", "not caught". **Keep** the line a caller needs that the code's names do not say.
- A design-document line grown with rejected options and history. **Keep** the choice and its reason; the history lives in git.
- A README section re-explaining a gate's internals. **Keep** how to run the gate and what it refuses.
- An instruction or guardrail line that lists the tests checking it. **Keep** the promise and a pointer to its proof; trimming a guardrail's line is an owner option.
- Build-file comments longer than their recipes. **Keep** the comment that explains a step the recipe cannot show.
- Description fields in catalogues, schemas and config grown into essays. **Keep** what a reader of that field acts on.
- One fact restated in the README, the design doc, a catalogue and the code. **Keep** the copy where its reader looks first.
- Comments that narrate history or argue with an imagined reviewer. **Keep** the reason behind a choice the code cannot show.

## Code and config

- The same recipe pasted into every target. **Keep** one copy the others call.
- Guards against hostile environments in single-owner tooling. **Keep** each, as with hardening above.
- Test files that are mostly fixtures, stubs and case tables; duplicate helpers. **Keep** the fixtures kept tests use and one copy of each helper.
- Flags, options, targets and dependencies nothing uses. **Keep** what anything calls (search the repo, its CI and the commands its docs show).

This list is where agents were seen to pile things up; a purge that finds a new pool names it in its PR body, and where this collection's `FEEDBACK.md` is imported also proposes its line here by a PR, in generic words.
