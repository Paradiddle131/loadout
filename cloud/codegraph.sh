#!/usr/bin/env bash
# Runs spannercg local-only for the session-start hook, the MCP server and the prompt hook: a Spanner backend
# named by the environment or a machine config would make index and sync publish to it and the server read
# from it, so neither reaches spannercg.
# `prompt-hook` answers only in a clone with a spannercg.json, and outside every clone for the one beside
# this one that has it: another repo's prompt gets nothing.
unset "${!SPANNERCG_SPANNER_@}" "${!SPANNERCG_REGISTRY_@}"
export XDG_CONFIG_HOME=/nonexistent
if [ "${1:-}" = index-clones ]; then
  # Index each clone beside this one that checks in a spannercg.json and print the names indexed: setup.sh runs it
  # because project threads run no plugin hook, and the session-start hook for other sessions. A run cut mid-index or
  # mid-sync leaves changes no later sync applies, so a clone short of fresh is rebuilt.
  command -v spannercg >/dev/null || exit 0
  sg() { timeout 60 spannercg "$@" >/dev/null 2>&1; }
  fresh() { case $(timeout 60 spannercg status --json 2>/dev/null) in
    *'"pendingChanges":{"added":0,"modified":0,"removed":0}'*'"state":"complete","pendingRefs":0'*) ;; *) return 1 ;; esac; }
  for c in "$(dirname "$0")"/../../*/spannercg.json; do
    [ -f "$c" ] && r=$(cd "$(dirname "$c")" && pwd) && [ -d "$r/.git" ] || continue
    x="$r/.git/info/exclude"
    if ! grep -qsx '.spannercg/' "$x"; then
      mkdir -p "$r/.git/info"; [ -s "$x" ] && [ -n "$(tail -c1 "$x")" ] && echo >> "$x"; echo '.spannercg/' >> "$x"
    fi
    if (cd "$r" && { sg sync; fresh || { sg index && fresh; }; }); then basename "$r"; else echo "cloud: code graph index of $r failed" >&2; fi
  done
  exit 0
fi
[ "${1:-}" = prompt-hook ] || exec spannercg "$@"
set -- "$(dirname "$0")"/../../*/spannercg.json
[ $# = 1 ] && [ -f "$1" ] && only=$(cd "$(dirname "$1")" && pwd)
exec python3 -c '
import json, os, subprocess, sys
try:
    d = json.loads(sys.stdin.read())
    cwd = d.get("cwd") or os.getcwd()
    top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    if top and not os.path.isfile(os.path.join(top, "spannercg.json")) or not top and not sys.argv[1]:
        sys.exit(0)
    d["cwd"] = cwd if top else sys.argv[1]
    subprocess.run(["spannercg", "prompt-hook"], input=json.dumps(d), text=True, timeout=25)
except Exception:
    pass  # a prompt hook never stops the prompt
' "${only:-}"
