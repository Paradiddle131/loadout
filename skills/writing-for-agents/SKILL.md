---
name: writing-for-agents
description: Writing documents for agents. Use when creating or editing skills, or modifying AGENTS.md or CLAUDE.md.
license: MIT
metadata:
  upstream: https://github.com/mattpocock/skills
  upstream-path: skills/productivity/writing-for-agents
  upstream-commit: 321658273cb1d20b76026717d027d505790106d4
---

Use this for any document an agent reads: a skill, `AGENTS.md`, `CLAUDE.md`, or a doc reached by a pointer.

For a skill, also read [`SKILL-MECHANICS.md`](SKILL-MECHANICS.md).

## Style

- Use short, plain sentences. Keep each under 20 words.
- Put one rule in each bullet.
- Cut anything the agent does not need.
- Give the reason only when the agent cannot act without it.
- Do not write history, dates or past decisions. Git keeps those.
- Link to a file instead of restating it.
- Delete any sentence the model already follows by default.
- State the target. Use "never" only for a hard guardrail.
- Use common words the model already knows.
- Define any word you coin.
- Repeat a long phrase as one word, once it is defined.

## Pointers

A pointer names a file and says when to read it. Its wording decides whether the agent reads the file.

- Put the key word first.
- Give each case one trigger.
- Merge synonyms that name the same case.
- Do not repeat what the file already says about itself.
- If the agent misses the file, sharpen the pointer before you move material.

## Layout

- Put the steps first, in order.
- Put reference after the steps.
- Move reference that only some cases need into its own file, behind a pointer.
- Keep a concept's definition, rules and caveats under one heading.
- Split a long file where a later step tempts the agent to rush the current one.
- Split only when the cut is worth the extra file.

## Steps

- End every step with a done-when condition.
- Make the condition clear: the agent can tell done from not done.
- Make the condition complete: "every changed file checked", not "checks done".
- Sharpen a vague condition before you hide later steps.
- Hide later steps only across a real hand-off, such as a subagent.

## Upkeep

- Keep each rule in one place.
- Delete any line that is stale or off the task.
- Test the document by running it. Change it only when a run shows a fault.
- Set a word budget for each document. Cut before you add.
