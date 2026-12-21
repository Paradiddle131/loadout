#!/usr/bin/env bash
# Linked into ~/.local/bin as gh, gcloud, bq and gsutil by cloud/setup.sh. Project threads run no Claude Code hooks,
# so the merge guard and the $0 guard also run here, on the real command line. A reminder, not a wall.
# gh: a PR merge goes only when `merge-guard.py --check` passes and it names the checked head. The others: gcp/guard.py.
set -u
me=$(basename "$0") cloud=$(dirname "$(readlink -f "$0")")
real=$(type -ap "$me" | while read -r c; do [ "$(readlink -f "$c")" = "$cloud/shim.sh" ] || { echo "$c"; break; }; done)
[ -n "$real" ] || { echo "$me: not installed" >&2; exit 127; }
line=$(printf '%q ' "$me" "$@")
if [ "$me" = gh ]; then
  # Any mention of a merge endpoint, whatever the method or an alias: checked, then pinned to the checked head.
  if [[ "$line" =~ pulls/[^/\ ]+/merge || "$line" =~ pr\ merge ]]; then
    [[ "$line" =~ repos/([^/\ ]+/[^/\ ]+)/pulls/([0-9]+)/merge ]] ||
      { echo "merge-guard: refused: merge with cloud/skills/autopilot/scripts/merge.sh <pr>." >&2; exit 1; }
    head=$(python3 "$cloud/hooks/merge-guard.py" --check "${BASH_REMATCH[1]}#${BASH_REMATCH[2]}") || exit 1
    [[ "$head" =~ ^[0-9a-f]{40}$ && "$line" =~ sha=$head ]] ||
      { echo "merge-guard: refused: the merge must name the checked head (-f sha=$head)." >&2; exit 1; }
  fi
else
  why=$(python3 -c 'import json, os, sys; print(json.dumps({"tool_name": "Bash", "cwd": os.getcwd(), "tool_input": {"command": sys.argv[1]}}))' "$line" |
    python3 "$cloud/gcp/guard.py" | python3 -c 'import json, sys; t = sys.stdin.read(); print(json.loads(t)["hookSpecificOutput"]["permissionDecisionReason"] if t.strip() else "")')
  [ -z "$why" ] || { echo "$why" >&2; exit 1; }
fi
exec "$real" "$@"
