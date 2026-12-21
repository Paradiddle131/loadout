#!/bin/bash
# Writes the text of this clone's RULES.md, FEEDBACK.md and cloud/CLAUDE.md into the CLAUDE.md of the clones' parent,
# where cloud sessions start. A project thread loads that file but expands no @import in it, and loads no
# ~/.claude/CLAUDE.md, so the text goes in whole. Run by cloud/setup.sh and the session-start hook; the file is
# regenerated each time, so edit the sources.
# Usage: bash cloud/memory.sh
set -u
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
slug=$(git -C "$ROOT" remote get-url origin 2>/dev/null | sed -nE 's#.*github\.com[:/]([^/]+/[^/.]+)(\.git)?$#\1#p')
ours() { head -1 "$1" | grep -q "^<!-- Written by .*/cloud/memory.sh;"; }
[ ! -e ~/.claude/CLAUDE.md ] || ! ours ~/.claude/CLAUDE.md || rm -f ~/.claude/CLAUDE.md # an older setup wrote it
f="$(dirname "$ROOT")/CLAUDE.md"
[ ! -L "$f" ] || [ -e "$f" ] || rm -f "$f" # a dangling link: never write through it
if [ -e "$f" ] && ! ours "$f"; then
  echo "memory: $f is not ours; left as it is"
  exit 0
fi
{
  echo "<!-- Written by $ROOT/cloud/memory.sh; regenerated every session. -->"
  echo "The collection of skills, ways and rules below is cloned at \`$ROOT\`${slug:+ (\`$slug\` on GitHub)}; its relative links start there."
  for part in RULES.md FEEDBACK.md cloud/CLAUDE.md; do printf '\n'; cat "$ROOT/$part"; done
} > "$f"
