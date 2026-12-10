---
name: report-kit
description: "Use when building or restyling an HTML report page (a data report, an eval report, a decision write-up, an explainer, a pitch) in any repo: the house kit of tokens, components and checks for one standalone page. Not for architecture diagrams or slide decks."
---

A report page is one standalone HTML file.
Its content comes from its brief and its data. This skill gives it the look and the checks.

The kit is in [`kit/`](kit/). [`bin/build.cjs`](bin/build.cjs) inlines it. [`bin/check.cjs`](bin/check.cjs) checks the page.
The markup contracts and the defaults are in [REFERENCE.md](REFERENCE.md).

## Steps

1. **Brief.** Write `PRODUCT.md` beside the page, from [`templates/PRODUCT.md`](templates/PRODUCT.md).
   A stranger must be able to test the finished page against its lines.
2. **Direction.** Use the impeccable skill.
   Read its craft floor (`reference/craft-floor.md`) before every edit.
3. **Restyle.** Keep each part's shape: its container, its controls, its order.
   Change a shape only when the owner names it as the problem.
   A new shape is a redesign. Show the owner an option beside the current part first.
4. **Compose** from the kit's components, following [REFERENCE.md](REFERENCE.md).
   A generator writes the markup and the build markers. See [`tests/build_fixture.py`](tests/build_fixture.py).
   Draw diagrams with the `draw-architecture` skill. Choose charts with the dataviz skill, then draw them with `ReportKit.plot`.
5. **Build.** Run `node bin/build.cjs <page.html>`.
   Rerun after any kit or generator change.
6. **Check, before the first publish.** Run `node bin/check.cjs <page.html>` until it prints `0 problems`.
   Then run the impeccable detector and audit.
   Look at the page in both themes and at a phone width. `--shots <dir>` saves the pictures.
   Last, an agent that sees only the page reads it; fix what it misreads.
7. **Compare.** Hold each changed part against its "before" shot.
   If it reads worse, keep the before.
8. **Record.** List the page's departures from the kit's defaults, and why, in `DESIGN.md`.
   Start from [`templates/DESIGN.md`](templates/DESIGN.md).

The page is done when the checker and the detector are clean, the audit has no P0 or P1, and every brief line holds, and that reader misread nothing.

## Gaps in the kit

Build a workaround in the page's own files.
Propose the generic fix as a PR on the repo that holds this skill.
Include what you hit and its evidence.
The owner reviews it before merge.

Requirements: Node, Playwright with Chromium (`npx playwright install chromium` if it is missing), and network access to Google Fonts.
