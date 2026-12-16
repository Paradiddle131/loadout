---
name: epic-hunt
description: "Use when looking for the next epics or directions to build in a repo, or when closing an idea that failed its test."
---

# Epic hunt

Find the few epics worth building next, and never rebuild a known dead end.
"Nothing big now" is a valid result.

## Steps

1. **Read the dead ends.** List the repo's closed `no-go` issues.
   Skip any idea one covers, unless its `Reopen if` line has come true; then say what changed.
   Re-check parked issues' pick-up lines too: close the dead, re-word the fired.
   Done when every candidate is checked.
2. **Gather evidence.** Count real demand and failures (questions asked, refusals, failed runs), sourced.
   Grep before calling anything missing, and name the file that shows the gap.
   For an outside view, compare briefly with products, papers and standards, cited.
   Done when each candidate has a count.
3. **Propose a few epics.** Each opens with one cheap go/no-go test as its first issue.
   Its bar is fixed before it runs ("at least 50 of 100 cleared"), tests the need, not the fix, so today's state can fail it, and is mechanical or blind, never the proposer's grade.
   Done when every epic has such a test.
4. **Review.** Get independent reviews from different angles before filing; one rechecks every cited number and source.
   Done when each finding has a decision.
5. **Harden.** Apply what holds up. Cut scope rather than add.
   Done when every epic passes step 1's check again, and the plan is no bigger than before review.
6. **File and build.** File with the `issue` skill, as the repo files new scope; build once it is approved.
   Run each go/no-go test first, a measured one by the `experiment-preflight` skill.
   A pass unlocks the epic. A fail closes it as a no-go. A broken run is no verdict.

## No-go record

A no-go is an idea tested against its bar and failed.
Close it (as not planned, where the tracker has that), label it `no-go`, and comment:

- **Tested:** what was measured, the result and the bar, such as "26 of 100 cleared, bar 50".
- **Date:** the day of the verdict.
- **Reopen if:** the change that would make it worth testing again.

Label the issue a future hunt would propose again: the epic, or the idea's issue.
A choice made without a test is not a no-go.
