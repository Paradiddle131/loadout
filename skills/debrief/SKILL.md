---
name: debrief
description: "Use when the owner comes back after agents worked while they were away (scheduled wakes, long sessions, one repo or several) and asks what happened, what needs them, or to be caught up: one short visual pitch of the big picture."
---

# Debrief

The owner reads a debrief to catch up. It replaces the issues, PRs and logs.
Keep it short, plain and visual.

## What it holds

- The big picture first: where the work stands against its goal, as a picture.
- Attention items: what went wrong, what is blocked, what needs a decision, what could improve.
- Give each attention item its cost and what clears it.
- Every change gets a line, formatted as [`landings.md`](landings.md) says.
- The expected gets one short line, or none.
- Drop sections with nothing to say.
- After a cleanup, chart each measure with the purge skill's trend script: before, low, now; flag regrowth.
- End on numbered questions for the owner, when any wait.
- Each question gives the decision, the recommended answer, and one line of why.
- Word each question so a yes or no answers it. Post each as a decision card too, if the host has them.
- Use plain English; gloss each term where it appears.

## The form

- Make a short deck: a few slides, each with a headline and at most three short lines or one chart.
- Use the host's slide-deck type if one exists. Otherwise build HTML slides.
- Past six questions, use a second closing slide.
- No deck possible: one page, same rule.
- Chart what a picture shows better. Show a run's start and end as one time span.
- Pick a fresh look each time. A repo's design system applies.
- Build in the scratchpad, never the target repo. Publish as an artifact.
- The chat reply is a line or two, plus the link.

## Steps

1. Set the window: from when the owner last looked to now (`date -u +%FT%H:%MZ`).
2. Gather facts, read-only. For a large window, give the reading to a subagent.
3. Check each run's last word against the record. Audit a suspect review with the `handoff-auditor` agent.
4. Write down what you find. Do not fix it.
5. Before publishing, give the draft to a subagent with no other context.
   Ask where the work stands and what the owner must do. Fix until it can answer.
6. Take closing answers by number. Ask in chat only what stays open.

Done when the owner can tell from the artifact alone where the work stands, what went wrong, and what to do next.
