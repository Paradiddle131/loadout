---
name: experiment-preflight
description: Use before starting or resuming any paid, quota-bound or long measured pass (a model eval, a benchmark, a load test), and before freezing a question set or changing a scorer.
---

# Experiment preflight

A broken setup wastes the pass's budget. Check the setup first.

Each step ends with evidence pasted into the preflight record. A sentence is not evidence.
Start only when all eight steps have evidence. Mark a step N/A with its reason.
On resume, repeat steps 2 and 7, and paste the guard's `status`.
Never use a paid model where the repo requires free ones.

## Outcomes

Each run ends `ok`, `wrong` or `infra`.
`infra` means the measured path did not run: a tool error, a refused source, a rate limit.
Classify `infra` from the trace, not the answer text. Infra runs never count in a score.

## Steps

1. **Question.** Write the question, the result that changes a decision, and that decision.
2. **Canary.** Run one easy and one hard case through the whole path, unlogged.
   Paste trace lines showing the tool working. An easy-case miss is a setup fault.
3. **Parity.** Dump each setup's full configuration and diff them. Every diff line is the variable under test.
4. **Scorer.** Test a new scorer on a wrong, an empty, a refused, a reworded-correct and a tool-error run.
5. **Question set.** A reviewer who did not write the cases checks them. Freeze with a version and a hash.
6. **Budget.** Run the pass through the guard, with limits from the owner's go. Quote the go.
7. **First results.** Read each early run in full. Stop if the change under test does not show.
8. **Record.** Save the configuration, versions, the guard's final `status`, and set-aside runs. Link it.

## The guard

`skills/experiment-preflight/scripts/budget_guard.py` counts runs, cost and infra failures.
Exit codes: `0` go on, `3` a limit is reached, `2` refused. Any non-zero code stops the loop.

```bash
G="python3 skills/experiment-preflight/scripts/budget_guard.py --state runs/pass.json"
$G --max-runs 40 --max-cost 5 --go "<owner's words or link>" init
while $G start; do
  read -r outcome cost < <(run_one_case)   # prints "ok|wrong|infra <cost>"
  $G record --outcome "$outcome" --cost "$cost" || break
done
$G status
```

Flags, before the subcommand:

- `--state FILE`: the state file. One per owner's go.
- `--max-runs N`: run limit. `init` needs it.
- `--max-cost X`: cost limit. Then `record` needs `--cost`.
- `--max-infra-failures N`: default 2. Above 2, the `--go` text must name it.
- `--go TEXT`: `init` only. A quote of, or link to, the owner's go.

Subcommands: `init`, `start` (reserve a run), `record --outcome ok|wrong|infra [--cost C]`, and `status`.

Limits are fixed at `init`. A new go means a new state file.
