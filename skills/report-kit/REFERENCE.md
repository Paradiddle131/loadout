# Kit reference

Each component is a CSS file in [`kit/`](kit/) and, if it acts, a JS file with `init(root)`.
Classes start with `rk-`. Scripts add one global, `window.ReportKit`.

## Build markers

```html
<style>
/* report-kit:css tokens base section table-sort tip */
</style>
<!-- report-kit:vendor plot -->
<script>
/* report-kit:js table-sort tip */
</script>
```

- `css`: the CSS components. Must name `tokens`. `all` names every component.
- `js`: the script components.
- `vendor`: `plot` (d3, then Plot) or `d3`. Put it before the `js` marker.
- `scope=<selector>`: runs the kit inside one element of a larger page.
- Dependencies come along: `dots`, `slope` and `highlight` bring `marks`.

Components: `tokens base section marks dots bar range grade tint slope tabs switch filter fold step dialog table-sort tip highlight plot-theme`.

## CLI

- `node bin/build.cjs <page.html>...`: inlines the kit and vendored libraries. Refuses a file whose sha256 differs.
- `node bin/build.cjs --list`: prints the component names.
- `node bin/check.cjs <page.html>...`: checks six widths, light and dark, and 200% text.
- `--quick`: 400 and 1280 pixels only. `--shots <dir>`: saves a PNG per width and theme.
- `--selftest <page.html>`: plants one case of each check and fails unless each is found.

## Global API

- `ReportKit.init(el)`: wires an element added later, once.
- `ReportKit.grade(root)`: grades rows added later.
- `ReportKit.plot(el, spec)`: draws a chart. `spec(theme, width)` returns Plot options. Redraws on theme or width change.
- `ReportKit.plotTheme(el)`: the resolved tokens and Plot options.
- `ReportKit.tabs.open(id)`: opens a part. Fires `rk:tab` with the part's id.
- `ReportKit.switches.set(name, value)`: sets a switch. Fires `rk:switch` with `{name, value}`.
- `ReportKit.dialog.open(id, from)`, `.close(id)`: open or close a dialog.
- `ReportKit.fold.current(el, text)`: names the current choice on a fold button.
- `ReportKit.tip.show(el)`, `.hide()`, `.pin(el)`, `.unpin()`: control the bubble.
- `ReportKit.tableSort.sort(...)`, `.apply(table, col, kind, dir)`: sort from page code. Fires `rk:sort` with `{table, key, dir}`.
- `ReportKit.highlight.off()`: clears a lit highlight.

## Page and section

- `.rk-wrap`: page column. `.rk-title`: h1. `.rk-lede`: opening sentence.
- `.rk-section` with `.rk-head`: a section and its head, a heading over a 2px rule. `.rk-head-tools`: its controls.
- `.rk-sr`: screen-reader text only.
- `ul.rk-rows`: finding rows. Each row holds text and a `.rk-pic`.
- `dl.rk-glossary`: definitions. Each `div` has an `id` for a bubble's "more" link.
- `.rk-split`: side column beside a stage. Wraps above it when the stage gets under 60% of the row.
- `.rk-aside`: side column on the raised panel. `--aside` sets its width (16rem default). `.rk-dense` halves its padding.
- `.rk-stage`: the stage, on the ground.
- `.rk-fold` with `aria-controls`: the column's button, shown when stacked. `.rk-fold-cur` holds the current choice.
- `data-rk-fold-pick`: a click folds the part again and returns focus to the button.
- `aria-current="true"` on a column link: the chosen one. Pickers use `aria-pressed`.
- `.rk-parts`: sibling parts side by side, each at least 18rem. `.rk-part`: a part with a 1px rule.
- `.rk-fig`: a figure with its drawing, key (`.rk-key`) and caption.

## Marks and pictures

- `<i class="rk-mark" data-k="ok|no|warn|bad|info">`: status shape. Circle, ring, square, diamond, triangle.
- `data-k` also works on dots, fills, slope points and lines.
- A mark with no `data-k`: a small ink dot for a missing outcome.
- `span.rk-marks` with `role="img"` and `aria-label`: a run of outcomes.
- `ul.rk-key`: a legend, for marks with no text label. Items carry `data-tip` and `data-lit`.
- `i.rk-swatch` with `data-g`: a key mark for a grade.
- `span.rk-dots`: exactly 100 `<i>` elements, in column order. `--cols` (default 20) sets the width.
- `.rk-bar` with `.rk-track` and `.rk-fill`: a bar. Value 0-100 in `--v`. `.rk-meter`: a number over a thin bar.
- `.rk-range` with `.rk-ruler`, `.rk-scale`, `.rk-span`, `.rk-at`, `.rk-end`: a range. `--lo`, `--hi`, `--p` set its ends.
- `.rk-slopes`, `.rk-slope`, `.rk-slope-plot`, `.rk-ln`, `.rk-pt`, `.rk-n`, `.rk-xl`: a slope. SVG `viewBox="0 0 100 100"`, `y = 100 - value`.
- `data-rk-grade="60 80"`: grades `.rk-fill` and `.rk-span` inside as `data-g` lo, mid or hi.
- `data-rk-grade-dir="down"`: lower is better.
- `.rk-tint` with `--v`: a tint for a number cell. `--tint` sets its hue. `data-rk-tint="down"`: lower is better.
- `data-lit="<kind>"` on a trigger, `data-rk-lit-scope` on a scope: a highlight. Default scope: the nearest table.

## Steps, dialog, tabs, switch, filter

- `.rk-step`: a row with `.rk-step-pair` (Previous, Next), `.rk-step-pos` (live), `.rk-step-end`. `a.rk-step-btn` shares the look.
- Your script swaps the items and sets `disabled` at the ends.
- `data-rk-open="<id>"` on a button: opens a dialog modally.
- `dialog.rk-dialog` with `.rk-dialog-top` and `.rk-dialog-close`: the dialog. Its h2 takes `tabindex="-1"`.
- `nav.rk-tabs` with `role="tablist"` and `a[role=tab]`: the tab strip. Each `[role=tabpanel]` is a part.
- `.rk-switch` with `data-rk-switch="<name>"`: a switch. Buttons carry `data-value`.
- `data-rk-when="<name>=<value>"`: shows an element only while that value is chosen.
- `details.rk-filter` with `data-rk-filter`: a filter. `.rk-filter-count` says "N off". Your page filters on `change`.

## Tables

```html
<div class="rk-table-wrap">
<table class="rk-table rk-stack" data-rk-sort data-rk-flip>
  <thead><tr>
    <th scope="col" data-sort="default"><button type="button"><span class="rk-label">Option</span></button></th>
    <th scope="col" class="rk-num" data-sort="number"><button type="button"><span class="rk-label">On time</span></button></th>
  </tr></thead>
  <tbody><tr><th scope="row">Own van</th><td class="rk-num" data-v="78">78</td></tr></tbody>
</table></div>
```

- `data-rk-sort`: makes the table sortable.
- `data-sort`: `default` restores page order; `number` sorts highest first; `text` sorts A to Z. A second press reverses.
- `data-rk-sort="toggle"`: two states only. Each press flips its column.
- `aria-sort` on a head: starts sorted that way.
- `data-v`: a cell's sort value. Otherwise its text.
- `data-rk-sort-restored="..."`: announces page order returning.
- `data-rk-sort-group="<name>"`: tables in one group sort together.
- `data-rk-flip`: rows slide to new places, except under reduced motion.
- `rk-stack`: stacks each row below `data-rk-stack-at` (default 56rem).
- `rk-stack-compact`: stacked rows keep only each number's mark.
- `.rk-num`: right-aligned number cell. `.rk-wide`: a cell spanning a stacked row.

## Bubbles

- `data-tip="..."`: any element gets the bubble on hover, focus and tap.
- `.rk-term`: a word with a dotted underline.
- `<div class="rk-tip" id="rk-tip" data-pin hidden>`: the bubble. The kit makes one if missing.
- `data-pin`: a click or Enter pins the bubble.
- `data-tip-more="#id"` with `data-tip-more-label`: a link to a longer entry.
- `data-tip-title`: a pinned bubble's title.
- `.rk-tip-handle`, `.rk-tip-close`, `.rk-tip-more`, `is-pinned`, `is-dragging`: bubble parts and states.

## Charts

```html
<figure class="rk-chart" id="trend">
  <figcaption>On-time orders in 100, over twelve weeks</figcaption>
  <div class="rk-chart-plot"></div>
</figure>
<script>
ReportKit.plot(document.getElementById("trend"), (t) => ({
  ariaLabel: "One sentence that says the chart",
  marks: [Plot.line(DATA, { x: "week", y: "v", stroke: "name" })],
}));
</script>
```

Plot cannot read CSS variables. Pass colours from `t`, and size text from `t.fontPx`.

## Tokens

Values: [`kit/tokens.css`](kit/tokens.css).

- `--paper`, `--ink`: ground; every word, number and rule.
- `--line`: accent for focus, selection, underlines, first series.
- `--hair`, `--row`: hairlines and tracks; row hover.
- `--ok`, `--warn`, `--bad`, `--info`: status colours, each with a shape.
- `--viz-1` to `--viz-4`: chart series.
- `--tip`, `--tip-ink`, `--scrim`, `--shadow`: bubble, dialog scrim, bubble lift.
- `--panel`: the raised surface for a side column.
- `--sans`: Atkinson Hyperlegible Next.
- `--t-word`, `--t-num`, `--t-find`, `--t-head`, `--t-title`, `--t-tip`, `--t-chart`: type scale.
- `--w-head`, `--lh-word`, `--track-word`: heading weight, leading and tracking.
- `--grade-hi`, `--grade-mid`, `--grade-lo`: grades.
- `--s1` to `--s7`: space. `--gap-section`, `--gap-part`, `--gap-item`: space above each level.

Shared with draw-architecture's `sheet.css`: `--paper`, `--ink`, `--hair`, `--sans`. `--line` matches `--cobalt`; `--viz-2` matches `--vermilion`.

## Checks the checker enforces

- Raw colours outside a `:root` token block. SVG brand colours are exempt.
- Gradient text, emoji, and the fonts Inter, Roboto, Arial and Helvetica.
- Dark tokens in all three blocks: the media query, `:root:not([data-theme="light"])`, and `[data-theme="dark"]`.
- Sideways scroll, and a blank tail past the last content.
- Clipped, overflowing or overlapping text.
- Text under 4.5:1 against its ground, or 3:1 when large.
- Focus that changes nothing visible.
- Tabs, switches, sorts, highlights and bubbles that do not do their job.
- Sort presses in order: first direction, reverse, reverse again. Group tables must match.
- A control that cannot be reached and pressed.
- Console errors, an unloaded web font, a switch over four segments.
- A heading paler than its text, or one that skips a level going down.

## Page standards (defaults, not enforced)

- The first screen answers the brief's question. A data report leads with three to five headline numbers.
- A headline number stands beside a target, a prior period, or the best option.
- No muted text. Rank by weight, size and space.
- One family. Words 1rem, numbers 1.375rem bold, tabular numerals.
- Plain labels. Explanations go in a bubble.
- No process metadata, winner badges, emoji icons, gradient text or eyebrows.
- Colours only from tokens. Light and dark are both finished.
- Every status has a shape. Show a key only for unlabelled marks.
- Controls sit beside the section head they change.
- Three levels in a section: section, part, item. Never a box inside a box.
- Tables sort from the whole header. A comparison grid uses the two-state toggle.
- Proportions out of 100 are dot arrays. Budget splits are bars.
- A list of a screen or less shows whole. Longer lookup lists go in a scroll box or behind a filter.
- One item at a time: Previous and Next above it.
