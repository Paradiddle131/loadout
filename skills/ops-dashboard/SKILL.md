---
name: ops-dashboard
description: "Use when building or restyling a live operations dashboard (trends over time, filtered by repo, model or service) in any repo. Not for one-off report pages: use report-kit."
---

A dashboard page reads its data on open and stays right as the data grows.

## Steps

1. **Data.** Keep one raw JSON file per day; each row has `day` and its dimension (repo, model).
   Run [`scripts/rollup.py`](scripts/rollup.py) for day, week and month rollups.
   Done when each rollup stays under 300 KB at ten years.
2. **Page.** Follow the rules below; pick chart forms with the dataviz skill.
   Done when every rule holds.
3. **Polish.** Run the impeccable skill's polish in Operate mode, then its detector.
   Done when the detector is clean and no P0 or P1 is left.
4. **Check.** Run [`scripts/check.cjs`](scripts/check.cjs) on real data, then on years of synthetic data with three values per dimension.
   Done when it reports no errors and 0 reads on tab clicks, and you looked at every shot.

## Rules

- Dark neutral ground; colour marks only series and state.
- One top bar: tabs, filter, time range, an "updated" stamp (provenance in its tooltip). No captions or footers.
- One time range for all views: quick ranges, typed From/To (`now-7d` too), a calendar that opens on click.
- Label the filter by count: "All repos (2)", "2 of 3 repos", or the one name. Never hard-code today's set.
- One colour per dimension value on every view, and one legend above the charts.
- One measure per chart, split by the dimension. When sizes differ, plot % change and keep absolutes in the tooltip.
- Limits are dotted lines on the chart; a breach is named in its title.
- A plain stats row: value and change against the prior window, computed in the page.
- At most one table per view. A detail list goes in a hover on its stat.
- Grain follows the window: days to 120 days, weeks to two years, then months. A short window shows two weeks, shaded.
- Every chart has a focus button that opens it large, with legend and zoom.
- Tab labels count what needs attention.
- Read each file once per open, prefetch other tabs, redraw only on changed inputs.
- An empty chart says "No data in this time range". Long lists fold after about 15 rows.
