# Autopilot profile — <repo>

<!-- Copy to the target's docs/agents/autopilot.md. Every slot is optional; SKILL.md § Profile slots gives the defaults. -->

Unattended cloud wakes on this repo follow the `cloud:autopilot` skill with the slots below.
The routine prompt: "Follow `docs/agents/autopilot.md` in <repo> and do one wake."
Standing permission (owner): <what wakes may do without asking>.

## Merge policy

<none | labels that hold a reviewed PR, passed on the call: `AUTOPILOT_HOLD_LABELS="<label>" $AP/scripts/merge.sh <pr>` | PRs the owner merges: <categories>, labelled `owner-merges` | owner merges all: `AUTOPILOT_MERGE_POLICY=owner $AP/scripts/merge.sh <pr>`>

## Digest

Steering lines at the top of pinned issue #<n>: `Mode: full` and `Owner lane: none`.

## Queue

1. <epic link>: its sub-issues in order.

## Environment holds

<none | `<label>`: the item needs <what>; `<check command>` says this environment lacks it>

## Gates

`cloud`:
- <fast command: lint, unit tests>

`local` (leave out when cloud runs everything):
- <long command> — expect: <output>

## Never

- <repo-specific prohibition>

## Known conditions

- <symptom>: <check>; <workaround>.
