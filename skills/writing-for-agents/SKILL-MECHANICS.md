# Skill mechanics

Read [`SKILL.md`](SKILL.md) first. This file covers what only skills need.

## Frontmatter

- Keep `name`, `description` and `metadata` as they are.

## Invocation

- Keep `description` only if the agent must find the skill on its own, or another skill must call it.
- For a skill only the user types, set `disable-model-invocation: true`.
- Then `description` is a one-line summary for the user. Strip trigger lists.
- A description costs context on every turn. Keep it short.
- Put reference that several user-invoked skills need in a plain file outside the skill system.

## Splitting

- Split off a skill only for a distinct trigger word, or when another skill must reach it.

## Router skills

- Use a router when user-invoked skills are too many to remember.
- A router names each skill and says when to use it.
- A router only hints. It cannot run the other skills.
