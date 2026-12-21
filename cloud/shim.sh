#!/usr/bin/env bash
# Linked into ~/.local/bin as gh, gcloud, bq and gsutil by cloud/setup.sh. Project threads run no Claude Code hooks,
# so the merge guard and the $0 guard also run here, on the real command line. A reminder, not a wall.
# gh: a PUT to a PR's merge endpoint goes only when `merge-guard.py --check` passes. The others: gcp/guard.py.
set -u
me=$(basename "$0") cloud=$(dirname "$(readlink -f "$0")")
real=$(PATH=$(tr : '\n' <<<"$PATH" | grep -vxF "$(dirname "$0")" | paste -sd:) command -v "$me") ||
  { echo "$me: not installed" >&2; exit 127; }
line=$(printf '%q ' "$me" "$@")
if [ "$me" = gh ]; then
  pr=$(grep -oE 'repos/[^/ ]+/[^/ ]+/pulls/[0-9]+/merge' <<<"$line" | head -n 1)
  if [ -n "$pr" ] && grep -qw PUT <<<"$line"; then
    pr=${pr#repos/} pr=${pr%/merge}
    python3 "$cloud/hooks/merge-guard.py" --check "${pr%/pulls/*}#${pr##*/}" >/dev/null || exit 1
  fi
else
  why=$(python3 -c 'import json, os, sys; print(json.dumps({"tool_name": "Bash", "cwd": os.getcwd(), "tool_input": {"command": sys.argv[1]}}))' "$line" |
    python3 "$cloud/gcp/guard.py" | python3 -c 'import json, sys; t = sys.stdin.read(); print(json.loads(t)["hookSpecificOutput"]["permissionDecisionReason"] if t.strip() else "")')
  [ -z "$why" ] || { echo "$why" >&2; exit 1; }
fi
exec "$real" "$@"
