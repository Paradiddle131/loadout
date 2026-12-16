---
name: epic-hunt
description: "Use when looking for the next epics or directions to build in a repo, or when closing an idea that failed its test."
---

# Epic hunt

Find the few epics worth building next, and never rebuild a known dead end.

## Steps

1. **Read the dead ends.** List the repo's closed `no-go` issues and their `Reopen if` lines.
   Done when the list is in hand.
2. **Gather evidence.** Count real demand and real failures: questions asked, refusals, failed runs, gaps users hit.
   Quote counts and sources, never adjectives.
   Done when each candidate has a count.
3. **Propose a few epics.** Each opens with one cheap go/no-go test as its first issue.
   The test states its bar before it runs, such as "at least 50 of 100 cleared".
   Done when every epic has a test with a bar.
4. **Review.** Get independent reviews before filing.
   For example: one to three isolated reviewers from different angles, then one that reviews them all.
   Choose the shape yourself.
   Done when each finding has a decision.
5. **Harden.** Apply what holds up. Cut scope rather than add.
   Done when no epic matches a dead end whose `Reopen if` has not come true, and the plan is no bigger than before review.
6. **File and build.** File with the `issue` skill, as the repo files new scope; build once it is approved.
   Run each go/no-go test first, a measured one by the `experiment-preflight` skill.
   A pass unlocks the epic. A fail closes it as a no-go. A broken run is no verdict.

## No-go record

A no-go is an idea tested against its bar and failed.
Close it (as not planned, where the tracker has that), label it `no-go`, and comment:

- **Tested:** what was measured, the result and the bar, such as "26 of 100 cleared, bar 50".
- **Date:** the day of the verdict.
- **Reopen if:** the change that would make it worth testing again.

This comment is the closing evidence of a no-go epic.
Label the issue a future hunt would propose again: the epic, or the idea's issue.
A choice made without a test is not a no-go.
