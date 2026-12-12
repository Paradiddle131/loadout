---
name: ops-dashboard
description: "Use when building or restyling a live operations dashboard (trends over time, filtered by repo, model or service) in any repo. Not for one-off report pages: use report-kit."
---

A dashboard reads its data on open and stays right as it grows.

## Steps

1. **Data.** One raw JSON file per day; rows carry `day` and a dimension (repo, model).
   Run [`scripts/rollup.py`](scripts/rollup.py) for day, week and month rollups.
   Done when each rollup stays under 300 KB at ten years.
2. **Page.** Follow the rules below; chart forms from the dataviz skill.
3. **Polish.** Run the impeccable skill's polish in Operate mode, then its detector.
   Done when the detector is clean, no P0 or P1 left.
4. **Check.** Run [`scripts/check.cjs`](scripts/check.cjs) on real data, then on years of synthetic data, three values per dimension.
   Done at 0 problems, every shot seen.

## Rules

- Dark neutral ground; colour marks only series and state.
- One top bar: tabs, filter, time range, a data stamp. No captions or footers.
- Nothing in the top bar moves between tabs: `scrollbar-gutter: stable`, fixed widths, no bold active tab, overlaid badges.
- One time range for all views: quick ranges, typed From/To (`now-7d`), a calendar on click.
- Label the filter by count: "All repos (2)", "2 of 3 repos", or the one name.
- One colour per dimension value everywhere, one legend above the charts.
- One measure per chart, split by the dimension. When sizes differ, plot % change, absolutes in the tooltip.
- Charts share fixed plot edges. Keep every series in the tooltip; a hidden one breaks the shared crosshair.
- Limits are dotted lines; the chart title names a breach.
- A stats row: value and change vs the prior window.
- At most one table per view; detail lists go in a hover on their stat.
- Grain follows the window: days to 120 days, weeks to two years, then months. Short windows: two weeks.
- Every chart has a focus button (large, legend, zoom).
- Read each file once per open, prefetch other tabs, redraw only on changed inputs.
- No silent wrong data: the stamp turns amber and lists problems on hover: stale data, a fallback copy, a failed read, and the producer's coverage checks (history from the first commit, no missing days).
- Empty charts say so. Long lists fold.
