#!/usr/bin/env bash
# Runs spannercg local-only for the session-start hook, the MCP server and the prompt hook: a Spanner backend
# named by the environment or a machine config would make index and sync publish to it and the server read
# from it, so neither reaches spannercg.
# `prompt-hook` answers only in a clone with a spannercg.json, and outside every clone for the one beside
# this one that has it: another repo's prompt gets nothing.
unset "${!SPANNERCG_SPANNER_@}" "${!SPANNERCG_REGISTRY_@}"
export XDG_CONFIG_HOME=/nonexistent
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
