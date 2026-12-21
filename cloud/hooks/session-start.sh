#!/bin/bash
# Every-session hook for cloud sessions, registered by cloud/setup.sh from cloud/hooks/settings-hooks.json; setup also runs it.
# Stdout becomes session context: keep it to a few lines. Always exits 0.
set -u

# 1. The platform sets the deprecated UV_NATIVE_TLS, which makes uv warn on every call.
# Unset it for later Bash commands and keep the system certificates (the proxy CA).
if [ -n "${CLAUDE_ENV_FILE:-}" ] && [ -n "${UV_NATIVE_TLS:-}" ]; then
  printf 'unset UV_NATIVE_TLS\nexport UV_SYSTEM_CERTS=1\n' >> "$CLAUDE_ENV_FILE"
fi

# 1b. This repo's pre-commit hook runs the generic-content checks on what a session commits.
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
git -C "$ROOT" config core.hooksPath .githooks 2>/dev/null || true

# 1c. Rewrite the standing rules from this clone (a snapshot's copy can predate a move).
# Plugins load in place, so no skill setup is needed here.
bash "$ROOT/cloud/memory.sh"
target=$(cat ~/.claude/cloud-target 2>/dev/null)

# 1e. Re-run cloud/setup.sh when its inputs differ from the stamp it wrote, so a merged change reaches this session.
setup_stamp() { cat "$ROOT/cloud/setup.sh" "$ROOT/cloud/plugins.txt" "$ROOT/cloud/hooks/settings-hooks.json" ${target:+"$target/docs/agents/cloud-setup.local.sh"} \
  "$(dirname "$ROOT")"/*/spannercg.json 2>/dev/null | sha256sum | cut -d' ' -f1; }
if [ -n "$target" ] && [ "$(setup_stamp)" != "$(cat ~/.claude/cloud-setup.stamp 2>/dev/null)" ]; then
  if CLOUD_SETUP_REFRESH=1 timeout 200 bash "$ROOT/cloud/setup.sh" "$(basename "$target")" >/tmp/cloud-setup-refresh.log 2>&1; then
    echo "cloud: cloud/setup.sh changed since this environment's snapshot; re-ran it (/tmp/cloud-setup-refresh.log)"
  else
    echo "cloud: re-running the changed cloud/setup.sh failed; see /tmp/cloud-setup-refresh.log"
  fi
fi

# 1d. Other clones use cloud/githooks/ (no owner login or process id in a commit) unless they bring hooks;
# .git/config is untracked, so it is set here.
for g in "$(dirname "$ROOT")"/*/.git; do
  r=$(dirname "$g")
  [ "$r" = "$ROOT" ] && continue
  own=$(git -C "$r" config core.hooksPath)
  [ -z "$own" ] || [ "$own" = "$ROOT/cloud/githooks" ] || continue
  find "$g/hooks" -type f ! -name '*.sample' 2>/dev/null | grep -q . && continue
  git -C "$r" config core.hooksPath "$ROOT/cloud/githooks"
done

# 2. The VM ships Docker without its daemon; snapshots keep no processes.
if command -v dockerd >/dev/null && [ "$(id -u)" = 0 ] && ! docker info >/dev/null 2>&1; then
  # A stale pid file of a dead daemon makes dockerd refuse to start.
  if [ -f /var/run/docker.pid ] && ! kill -0 "$(cat /var/run/docker.pid)" 2>/dev/null; then rm -f /var/run/docker.pid; fi
  # On a cold VM containerd can outlast dockerd's 15 s wait; a second dockerd finds it up.
  for _ in 1 2; do
    setsid nohup dockerd >/tmp/dockerd.log 2>&1 < /dev/null &
    for _ in $(seq 30); do docker info >/dev/null 2>&1 && break 2; kill -0 $! 2>/dev/null || break; sleep 1; done
  done
  docker info >/dev/null 2>&1 && echo "cloud: dockerd started" ||
    echo "cloud: dockerd failed to start; see /tmp/dockerd.log"
fi

# 2a. Index each clone that checks in a spannercg.json, for the code graph cloud/setup.sh installs; its server
#     follows later edits. A run cut mid-index or mid-sync leaves changes no later sync applies, so a clone short of
#     fresh is rebuilt.
sg() { timeout 60 "$ROOT/cloud/codegraph.sh" "$@" >/dev/null 2>&1; }
fresh() { case $(timeout 60 "$ROOT/cloud/codegraph.sh" status --json 2>/dev/null) in
  *'"pendingChanges":{"added":0,"modified":0,"removed":0}'*'"state":"complete","pendingRefs":0'*) ;; *) return 1 ;; esac; }
indexed=""
for c in "$(dirname "$ROOT")"/*/spannercg.json; do
  r=$(dirname "$c") g="$r/.git" x="$r/.git/info/exclude"
  [ -d "$g" ] && command -v spannercg >/dev/null || continue
  if ! grep -qsx '.spannercg/' "$x"; then
    mkdir -p "$g/info"; [ -s "$x" ] && [ -n "$(tail -c1 "$x")" ] && echo >> "$x"; echo '.spannercg/' >> "$x"
  fi
  if (cd "$r" && { sg sync; fresh || { sg index && fresh; }; })
  then indexed="$indexed $(basename "$r")"; else echo "cloud: code graph index of $r failed"; fi
done
# The nudge goes only to a session that starts in an opted-in clone or outside every clone.
top=$(git -C "${CLAUDE_PROJECT_DIR:-$PWD}" rev-parse --show-toplevel 2>/dev/null)
[ -z "$indexed" ] || { [ -n "$top" ] && [ ! -f "$top/spannercg.json" ]; } || echo "cloud: code graph indexed:$indexed. Ask spannercg_explore first, with projectPath set to the clone (without the tool: spannercg explore \"<question>\" there); local only, never run spannercg setup or connect."

# 2b. With a GCP project in $GCP_PROJECT, show its guard, fences and month-to-date cost.
# A target that declines the session's project says so in docs/agents/no-session-gcp (first line: the reason); the status then does not run.
gcp_repo=${target:-${CLAUDE_PROJECT_DIR:-}}
if [ -n "${GCP_PROJECT:-}" ] && [ -n "$gcp_repo" ] && [ -f "$gcp_repo/docs/agents/no-session-gcp" ]; then
  echo "cloud: GCP status skipped: $(basename "$gcp_repo") declines the session's GCP project (docs/agents/no-session-gcp: $(head -n 1 "$gcp_repo/docs/agents/no-session-gcp")); do not use it there."
elif [ -n "${GCP_PROJECT:-}" ]; then
  timeout 120 bash "$ROOT/cloud/gcp/status.sh"
fi

# 2c. Repeat save-work.sh's SKIPPED and UNSCANNED lines (it runs unseen) until a later push of that clone is scanned.
python3 - "$HOME/.claude/save-work.log" <<'EOF' 2>/dev/null || true
import re, sys
try:
    lines = open(sys.argv[1], encoding="utf-8", errors="replace").read().splitlines()
except OSError:
    sys.exit()
state, unscanned = {}, set()  # (worktree, branch) -> the line to repeat
for line in lines:
    m = re.match(r"\S+ (SKIPPED|UNSCANNED) (.+) \(([^()]*)\): ", line)
    if m:
        key = (m.group(2), m.group(3))
        if m.group(1) == "SKIPPED":
            state[key] = "did not push unsaved work: " + line
        else:
            unscanned.add(key)
        continue
    m = re.match(r"\S+ (.+) \(([^()]*)\) -> \S+ \S+$", line)
    if m:
        key = (m.group(1), m.group(2))
        if key in unscanned:
            state[key] = "pushed unsaved work NOT scanned for secrets (gitleaks missing): " + line
        else:
            state.pop(key, None)
        unscanned.discard(key)
for said in list(state.values())[-10:]:
    print("cloud: save-work " + said)
EOF

# 2d. A stale waiting label hides an item from every picker: list the target's open ones.
# Read-only, time-bounded under the hook's timeout.
if [ -n "$target" ] && [ -d "$target" ] && [ "$target" != "$ROOT" ]; then
  if waits=$(cd "$target" && timeout 30 bash "$ROOT/cloud/skills/autopilot/scripts/stale_waits.sh" 2>/tmp/stale-waits.log); then
    [ -z "$waits" ] || printf '%s\n' "$waits" | sed 's/^/cloud: waiting label: /'
  else
    reason=$(tail -n 1 /tmp/stale-waits.log 2>/dev/null)
    echo "cloud: waiting labels could not be listed (${reason:-no message: the time bound, or a crash}); run cloud/skills/autopilot/scripts/stale_waits.sh from the target"
  fi
fi

# 3. Multi-repo sessions skip the target's own hooks: run its SessionStart commands here.
if [ -n "$target" ] && [ -d "$target" ] && [ "${CLAUDE_PROJECT_DIR:-}" != "$target" ]; then
  echo "cloud: multi-repo session; target repo is $target: cd there and read its CLAUDE.md / AGENTS.md first."
  python3 - "$target/.claude/settings.json" <<'EOF' |
import json, sys
try:
    s = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(0)
for m in s.get("hooks", {}).get("SessionStart", []):
    if (m.get("matcher") or "startup").find("startup") < 0:
        continue
    for h in m.get("hooks", []):
        if h.get("type") == "command":
            print(h["command"])
EOF
  while IFS= read -r cmd; do
    (cd "$target" && CLAUDE_PROJECT_DIR="$target" timeout 240 bash -c "$cmd") ||
      echo "cloud: target hook failed: $cmd"
  done
fi
exit 0
