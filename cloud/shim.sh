#!/usr/bin/env bash
# Linked into ~/.local/bin as gh, gcloud, bq and gsutil by cloud/setup.sh. Project threads run no Claude Code hooks,
# so the merge guard and the $0 guard also run here, on the real command line. A reminder, not a wall.
# gh: a PR merge goes only when `merge-guard.py --check` passes and it names the checked head. The others: gcp/guard.py.
set -u
me=$(basename "$0") cloud=$(dirname "$(readlink -f "$0")")
real=$(type -ap "$me" | while read -r c; do [ "$(readlink -f "$c")" = "$cloud/shim.sh" ] || { echo "$c"; break; }; done)
[ -n "$real" ] || { echo "$me: not installed" >&2; exit 127; }
if [ "$me" = gh ]; then
  refuse() { echo "merge-guard: refused: $1; merge with $cloud/skills/autopilot/scripts/merge.sh <pr>." >&2; exit 1; }
  # The command word must come first, and aliases can hide a merge: none are made or run here.
  case "${1:-}" in --version) ;; -*) refuse "put the gh command before its flags";; alias) case "${2:-}" in set|import) refuse "a gh alias can hide a merge";; esac;; api) ;;
    *) "$real" alias list 2>/dev/null | grep -q "^${1:-}:" && refuse "a gh alias can hide a merge";; esac
  merge="" sha="" mentions=0
  for a in "$@"; do
    shopt -s nocasematch
    [[ "$a" =~ pulls/.*(merg|%)|auto_?merge|/merges($|[/?])|mergePullRequest ]] && mentions=$((mentions + 1))
    shopt -u nocasematch
    [ "${1:-}" = pr ] && [ "$a" = merge ] && refuse "gh pr merge skips the records check"
    case "$a" in
      api|-X|PUT|-f|merge_method=merge|merge_method=squash|merge_method=rebase) ;;
      sha=*) [ -z "$sha" ] && sha=${a#sha=} || sha=twice ;;
      *) [[ "$a" =~ ^repos/[^/]+/[^/]+/pulls/[0-9]+/merge$ && -z "$merge" ]] && merge=$a || merge=other ;;
    esac
  done
  # A merge mention goes only as merge.sh's call: one endpoint, one sha naming the head the check passed.
  if [ "$mentions" -gt 0 ]; then
    [ "$mentions" = 1 ] && [ -n "$merge" ] && [ "$merge" != other ] || refuse "only one plain merge call passes here"
    pr=${merge#repos/} pr=${pr%/merge}
    head=$(python3 "$cloud/hooks/merge-guard.py" --check "${pr%/pulls/*}#${pr##*/}") || exit 1
    [[ "$head" =~ ^[0-9a-f]{40}$ && "$sha" = "$head" ]] || refuse "the merge must name the checked head (-f sha=$head)"
  fi
else
  line=$(printf '%q ' "$me" "$@")
  why=$(python3 -c 'import json, os, sys; print(json.dumps({"tool_name": "Bash", "cwd": os.getcwd(), "tool_input": {"command": sys.argv[1]}}))' "$line" |
    python3 "$cloud/gcp/guard.py" | python3 -c 'import json, sys; t = sys.stdin.read(); print(json.loads(t)["hookSpecificOutput"]["permissionDecisionReason"] if t.strip() else "")')
  [ -z "$why" ] || { echo "$why" >&2; exit 1; }
fi
exec "$real" "$@"
