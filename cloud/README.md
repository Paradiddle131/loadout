# Claude Code on the web

A cloud session starts with an empty `~/.claude`. This folder adds the plugins, standing rules, session hooks and fixes for known cloud VM problems.

## Set up an environment

1. Attach this repo to the environment, beside the repo you work on (the target).
2. Set the environment's Setup field to this line, naming the target:

   ```bash
   f=/home/user/loadout/cloud/setup.sh; if [ -f "$f" ]; then bash "$f" <target-repo>; else echo "loadout not cloned: setup skipped"; fi
   ```

   Without this repo cloned, setup is skipped and the session still starts.

The session-start hook reruns setup when its inputs change, so a merged change reaches the next session.

## What it does

| Piece | Effect |
|---|---|
| [`setup.sh`](setup.sh) | installs this repo's plugins, the pinned ones in [`plugins.txt`](plugins.txt), writes `~/.claude/CLAUDE.md`, installs gitleaks and a local code graph ([`codegraph.sh`](codegraph.sh)), and runs the target's `docs/agents/cloud-setup.local.sh` |
| [`CLAUDE.md`](CLAUDE.md) | the cloud VM's known conditions |
| [`hooks/`](hooks/hooks.json) | session start sets up the session; save-work pushes unsaved work to `claude/wip/*`; the merge guard requires passing gates and review records |
| [`gcp/`](gcp/README.md) | keeps an attached GCP project at $0.00 |
| [`githooks/`](githooks/pre-commit) | pre-commit checks in the other clones: no owner login, process id or secret in a commit |
| [`skills/`](skills/) | `autopilot`, `image-cache` |

## What a target repo declares

Optional files adjust the session:

- `docs/agents/cloud-setup.local.sh`: tools only that repo needs, run by setup.
- `spannercg.json`: index the repo for the code graph (MCP server and prompt hook).
- `docs/agents/no-session-gcp`: the repo uses no environment GCP project (first line: why); the session skips the GCP status and the guard refuses GCP commands there.
