#!/usr/bin/env bash
# Runs spannercg local-only for the session-start hook, the MCP server and the prompt hook: a Spanner backend
# named by the environment or a machine config would make index and sync publish to it and the server read
# from it, so neither reaches spannercg.
# `prompt-hook` from a folder in no indexed clone answers for the one clone beside this one with a spannercg.json.
unset "${!SPANNERCG_SPANNER_@}" "${!SPANNERCG_REGISTRY_@}"
export XDG_CONFIG_HOME=/nonexistent
[ "${1:-}" = prompt-hook ] || exec spannercg "$@"
set -- "$(dirname "$0")"/../../*/spannercg.json
[ $# = 1 ] && [ -f "$1" ] && only=$(cd "$(dirname "$1")" && pwd)
exec python3 -c '
import json, os, subprocess, sys
try:
    d = json.loads(sys.stdin.read())
    p = os.path.abspath(d.get("cwd") or os.getcwd())
    while p != "/" and not os.path.isdir(os.path.join(p, ".spannercg")):
        p = os.path.dirname(p)
    if p == "/" and sys.argv[1]:
        d["cwd"] = sys.argv[1]
    subprocess.run(["spannercg", "prompt-hook"], input=json.dumps(d), text=True, timeout=25)
except Exception:
    pass  # a prompt hook never stops the prompt
' "${only:-}"
