---
name: ops-dashboard
description: "Use when building or restyling a live operations dashboard (trends over time, filtered by repo, model or service) in any repo. Not for one-off report pages: use report-kit."
---

A dashboard reads its data on open and stays right as it grows.

## Steps

1. **Data.** One raw JSON file per day; rows carry `day` and a dimension (repo, model).
   Run [`scripts/rollup.py`](scripts/rollup.py) for day, week and month rollups.
   Done when each rollup stays under 300 KB at ten years.
2. **Page.** Follow the rules below; pick chart forms with the dataviz skill.
   Done when every rule holds.
3. **Polish.** Run the impeccable skill's polish in Operate mode, then its detector.
   Done when the detector is clean and no P0 or P1 remains.
4. **Check.** Run [`scripts/check.cjs`](scripts/check.cjs) on real data, then on years of synthetic data, three values per dimension.
   Done when it reports 0 problems and you looked at every shot.

## Rules

- Dark neutral ground; colour marks only series and state.
- One top bar: tabs, filter, time range, an "updated" stamp (provenance in its tooltip). No captions or footers.
- Nothing in the top bar moves between tabs: fixed widths, no bold active tab, overlaid badges counting what needs attention.
- One time range for all views: quick ranges, typed From/To (`now-7d`), a calendar on click.
- Label the filter by count: "All repos (2)", "2 of 3 repos", or the one name. Never hard-code today's set.
- One colour per dimension value everywhere, one legend above the charts.
- One measure per chart, split by the dimension. When sizes differ, plot % change, absolutes in the tooltip.
- Charts share fixed plot edges. Keep every series in the tooltip; a hidden one breaks the shared crosshair.
- Limits are dotted lines; a breach is named in the chart title.
- A plain stats row: value and change vs the prior window, computed in the page.
- At most one table per view; detail lists go in a hover on their stat.
- Grain follows the window: days to 120 days, weeks to two years, then months. Short windows show two weeks, shaded.
- Every chart has a focus button: large, with legend and zoom.
- Read each file once per open, prefetch other tabs, redraw only on changed inputs.
- Empty charts say so. Long lists fold after ~15 rows.
