---
name: draw-architecture
description: "Use when drawing an architecture or system diagram (components, boundaries, flows) for a README, PR, issue or doc, in any repo: the house diagram style, with its kit, logos and checks. Not for charts."
---

A diagram is a **sheet**: black ink on paper. Every mark means one thing, and the legend says what.

Use this style for architecture and system diagrams, unless the repo's `DESIGN.md` asks for another.

The kit in [`kit/`](kit/) builds one standalone HTML file per diagram. [`bin/check.cjs`](bin/check.cjs) checks it and exports PNGs.

## Steps

1. Read the system first. Take every box and arrow from code, deploy files or docs.
2. Tell one story per sheet. A second story gets a second sheet.
3. Give it a title: the system's name. No slogan, takeaway or subtitle.
4. Copy [`template.html`](template.html). Set the `<title>`, the `headline` to that title and an `aria-label` that describes the picture in prose.
5. Run `node bin/build.cjs <file>`. It refreshes the kit inside the file.
6. Draw with the API in [REFERENCE.md](REFERENCE.md). Use a 1200-unit viewBox and a 4-unit grid. Start at y 64.
7. Run `node bin/check.cjs <file>` until it reports 0 problems in every theme and mode. It writes `<name>.png` and `<name>-dark.png`.
8. Look at both PNGs. The checker proves geometry, not sense.
9. Embed the `<picture>` snippet the checker prints. Set `width` to the 1x width. Leave out `height`.

## Drawing rules

- Cobalt and vermilion are reserved. Each has one meaning per sheet. Everything else is ink.
- A white card is this repo's code. A grey card is a package's, named above its title.
- A boundary is a frame. It has no fill. Its title sits in its top line.
- Keep 8 units between a box and the box around it. Boxes either nest or stay apart.
- Avoid edge crossings and loose rows. Align frames on shared columns.
- Arrows give the order. No step numbers.
- Show a refusal at the step that refuses. Draw a branch beside the step it leaves.
- A dashed edge reads. A solid edge calls or writes.
- A chain line marks a part replaced elsewhere. Hatching marks the model. A tick marks a check. `=` marks parity.
- For two worlds, pass `modes`. Each stand-in gets a label per mode. Chain lines go solid where the thing is real.

## Text rules

- Type is Atkinson Hyperlegible Next and Mono. Nothing under 11 px.
- A card title is the only bold word.
- A card is its name plus one plain sentence, a small sample visual, or nothing. No title-and-tagline pairs.
- Group sibling parts as rows of one card, but not everywhere.
- No counts that go stale, no comparison with an option not built.
- No decorative icons, badges, gradients or shadows.

## Logos

- Use a logo only for a technology the sheet shows. Skip swappable details.
- Keep logos small, beside text. Place them only through the API.
- Add a logo with `bin/add-logo.cjs`.
- Record each logo's source and licence in [`logos/SOURCES.md`](logos/SOURCES.md).

## Board style

Use the board for readers outside the work. Set `style: 'board'`.

- A card's accent bar marks its role. State the roles in the legend.
- Logos are 20 units.

## Requirements

Node, and Playwright with Chromium. The checker also needs network access to Google Fonts.
