# The sheet's API

Call `Sheet.ready()` first, so text widths use the real fonts.
Any text or logo id can take a value per mode: `{lab: '…', gcp: '…'}`.

## Options

`Sheet(svg, options)`:

| Option | Meaning |
|---|---|
| `style` | `'sheet'` (default) or `'board'` |
| `headline` | the one line above the drawing |
| `logos` | the registry, `LOGOS`; `bin/build.cjs` fills it |
| `modes` | `[{id, label}, ...]`; the first is the default |
| `solidIn` | the mode where chain lines go solid |
| `bar`, `storageKey` | the switch's element; where its choice is saved |

## Calls

| Call | Draws |
|---|---|
| `S.frame({x, y, w, h, title, note, logo, edge})` | a boundary with a knocked-out title; `edge: 'bottom'` moves it to the bottom line |
| `S.card({x, y, w, h, title, lines, pkg, hatch, cls, tcls, logo, accent})` | a card; `lines` are strings or `{mono}`; `pkg`, `hatch`, `cls: 'phantom' \| 'quiet'` and `accent` set its look |
| `S.phantom({x, y, w, h, label})` | a chain-line outline around a group |
| `S.region({x, y, w, h, tone, title, role, edge})` | a role outline in cobalt or vermilion |
| `S.edge(d, {reads, tone, thin, both, noEnd, label, labels})` | a path with right-angle segments, such as `M0,0 H40 V20` |
| `S.tick(x, y)`, `S.equal(x, y)` | a check or a parity mark on a hop |
| `S.step(x, y, n)` | a numbered badge on the main path |
| `S.text(parent, x, y, s, cls, attrs)` | loose text |
| `S.legend(x, y, [[kind, label], ...], {column})` | the legend; `column: true` stacks it |
| `S.done({unmarked})` | call last. It bands frames, bridges crossings and builds the switch. `unmarked: {id: 'why'}` excuses a logo |

## Layout habits

- Put the first frame or card at y 64 or lower.
- Cards sit on the 4-unit grid, 32 apart in columns, 12 to 16 inside a frame.
- A card is 44 high with one line. Add 15 for each more line.
- Put a label 8 right of a vertical edge. Put it 6 above a horizontal edge, centred.
- Keep a card's top-right 30 units clear when it has a logo.
- Keep a step badge 12 from a card, a frame line or another badge.
