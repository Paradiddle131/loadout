# Landings

List every change that landed or waits in the window.
Give a line to each change that only reviewers read, or that none did.

## What gets a line

- Read default-branch pushes from `repos/<owner>/<repo>/activity?ref=<default>&per_page=100`, following `after`.
- Read PRs from `repos/<owner>/<repo>/pulls?state=all&sort=updated&direction=desc&per_page=100`, paging with `&page=N`.
- Read every open PR too.
- Give a line to each PR merged, closed or open in the window. Skip only the owner's own PRs.
- Give a line to each pushed commit with no merged PR. It landed outside review.
- For each force-push to the default branch, say whether the content changed. Name the commits removed.

## Order

Put what needs the owner first. Then, in full:

- a change that merged at the sensitive tier
- a change waiting on the owner: held, failing, unreviewed or closed unmerged
- a change that landed outside review or was force-pushed
- a change reviewed below its depth floor, or with no reviewer

Then the expected changes, one short line each: what it did, and its reviewers.
When none ran, write *gates only, no reviewer*.

## A full line

- What it does, in plain words.
- Its depth, its reviewers, and its `Not checked` lines.
- What it waits on, and any issues filed.
- A link to its record.

## Checking the review

- Use the newest `🤖 Gates` and `🤖 Review` records by an owner, member or collaborator.
- Flag a record that is missing, malformed, failing, or names another commit.
- Compare the record's `depth` with `skills/review/scripts/plan.py floor --base <base> --head <head>`.
  If the record is lower, write *reviewed at lower depth*. If the script cannot run, write *depth not checked*.
- Show numbers from a handoff as *per the handoff*.
