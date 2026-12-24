---
name: writing-for-agents
description: Writing documents for agents. Use when creating or editing skills, or modifying AGENTS.md or CLAUDE.md.
license: MIT
metadata:
  upstream: https://github.com/mattpocock/skills
  upstream-path: skills/productivity/writing-for-agents
  upstream-commit: 321658273cb1d20b76026717d027d505790106d4
---

For any document an agent reads: a skill, `AGENTS.md`, `CLAUDE.md`, or a doc behind a pointer.
For a skill, also read [`SKILL-MECHANICS.md`](SKILL-MECHANICS.md).

## What to say

- Give the goal, the reason and what done looks like. Prescribe steps, with exact commands, only where the order matters or a mistake is costly.
- Say what the agent cannot work out alone: a command, a trap, a decision, a limit. Delete what it does by default or can read in the code.
- Give a rule its reason in a clause unless it is plain. The agent then handles cases the rule did not name.
- State the target. "Never" and "always" are taken literally: keep them for hard guardrails, and say what they cover.
- Name the check to run, and say when delegating pays. "Verify carefully" and "always use a subagent" add cost, not accuracy.
- Put a rule that must hold every time in a hook or test too.

## Style

- Use short, plain, whole sentences, one rule to a bullet.
- Skip capitals and "IMPORTANT": the model over-applies them.
- Use common words. Define any word you coin.
- Leave history, dates and past decisions to git.
- Link to a file instead of restating it.

## Pointers

A pointer names a file and says when to read it. Put the key word first. If the agent misses the file, sharpen the pointer before you move material.

## Layout

- Put steps first, then reference. Move reference that only some cases need into its own file, behind a pointer.
- Keep a concept's definition, rules and caveats under one heading.
- Give a step a done-when where the agent could stop too soon. Make it checkable: "every changed file checked", not "checks done".

## Upkeep

- Keep each rule in one place. Copies drift apart, and the agent follows the stricter one.
- Add a line when agents have stumbled twice, not after one bad run.
- Test it by running it on real work.
- When the model changes, cut lines and restore one only if its stumble returns.
- Set a word budget. Cut before you add.
