---
name: debrief
description: "Use when the owner comes back after agents worked while they were away (scheduled wakes, long sessions, one repo or several) and asks what happened, what needs them, or to be caught up: one short visual pitch of the big picture."
---

# Debrief

The owner was away while agents worked; a debrief is the one thing they read to catch up, in place of the issues, PRs and logs, which are written for agents.
It is a pitch: short, plain English, visual, and built around **attention**, meaning what went wrong, what needs the owner, and what could be better.

## What it holds

- **The big picture first:** where the work stands against its scope, roadmap or vision, drawn as a picture, so the owner sees direction and distance left rather than a list of items.
- **Attention gets the space.** What went wrong, what is blocked, what the owner must decide, what could improve: each in a few plain lines, with its cost and what clears it.
- **Every change gets its line.** When anything landed, closed or waits, the attention part carries the lines [`landings.md`](landings.md) defines, after what needs the owner and is not a PR: risky and waiting changes in full, the expected one short line each.
- **The expected stays quiet.** Everything else that went as it should (no cost, rules held, nothing dropped) gets one short line or nothing; it earns detail only once it goes wrong.
- **Sections are a menu.** Usual ones: what happened, how the agents did, how the reviews did, what went wrong, what needs you and how to unblock, the next best action. Leave out any with nothing to say (nothing merged, closed, pushed or waiting; nothing blocks) and add any the work calls for.
- **End on what needs the owner,** whenever anything does: a closing slide (or block) of numbered questions, each a decision with the recommended answer and one line of why, worded so a yes, a no or a few words answer it; where only an action of the owner's clears it, the question names that action.
  It is a recap by number: the attention part keeps its items, order and full lines, and a question about a change `landings.md` lists in full points to that change's line.
  The closing slide may hold more than three lines, one per question; past about six questions, continue on a second closing slide.
  Strongly suggested, not required: leave it out when nothing waits on the owner.
- **Plain English for a reader outside the work**, by the standing rule on reports, with one departure: process metadata stays in the PRs and issues, and every term the deck or page shows is glossed in place, a few words beside it on screen where it appears; in a debrief that gloss takes the place of the rule's glossary line, and there is no glossary slide or block. A tooltip may add detail but is never a term's only gloss, since a presented, exported or touch-read deck never shows one.

## The form

- **A deck, whenever one can be made:** a few slides, each a headline and at most three short lines or one chart (the closing questions aside), which keeps the debrief brief and plain.
  Start from the host's slide-deck artifact type where it lists one, else build the deck as one HTML page of slides.
- **Fallback:** when no deck can be made, build one page under the same slide rule, block by block, and publish it as usual.
- Chart whatever a picture carries better than words: progress along a path, counts by state, time or wakes spent.
- A run's line carries when it started and ended as a span on its time (`02:07–03:13`), not a column of its own.
- Choose the look fresh for each debrief, from its content; a repo's own design system applies where it has one.
  Backgrounds may alternate tones; keep the light ones off near-white, easy on the eyes.
- Build it in the scratchpad, never in the target repo, and publish it as an artifact (with no artifact tool, send the file); the chat reply is a line or two and the link, since the artifact is the answer.

## Steps

1. **Window:** from when the owner last looked (their word, the last debrief, or when the schedule went on) to now (`date -u +%FT%H:%MZ`).
2. **Gather, read only:** commits on the default branch; the PRs of the window with their labels and records, read by [`landings.md`](landings.md); claims and handoffs on the issues; open owner questions; the collection's `friction` issue; and the final messages of the scheduled runs' sessions. For a large window, hand the reading to a subagent and ask it for facts, not prose.
3. **Check, don't relay:** test each run's last word against the record (a run that says "nothing to pick" is checked against the queue itself); when reviews ran and the owner asks, or a record looks off, audit them with the `handoff-auditor` agent and give its findings the space, its passes a line.
4. **Write down what you find but do not fix:** an issue, by the `issue` skill, or the repo's own place for review leftovers where its instructions name one; a review's nits stay on its PR record.
5. **Build, check with a fresh reader, then publish** the artifact.
   Before publishing, give the built deck or page to a subagent with no other context, and ask it where the work stands, what went wrong, what the owner must do next, and which terms it did not understand; fix whatever it could not tell, and ask again until it can.
6. **Offer the way forward:** take the closing slide's answers by number, and ask in chat only what it left open: whether to clear the blockers one by one, each with a plain explanation and a recommended step the owner answers yes, no or how; a prompt for a fresh session to carry the work on comes only once the path is clear.

Done when the owner can tell from the artifact alone where the work stands against its goal, what went wrong, and what they must do next.
