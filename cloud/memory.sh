#!/bin/bash
# Writes the text of this clone's RULES.md, FEEDBACK.md and cloud/CLAUDE.md, and spannercg's agent block where a clone
# opts in to the code graph, into the CLAUDE.md of the clones' parent, where cloud sessions start. A project thread loads that file but expands no @import in it, and loads no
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
  # spannercg's own agent block, which `spannercg install` would write to ~/.claude/CLAUDE.md, where threads never look,
  # with its shell command run through cloud/codegraph.sh, which keeps the graph local.
  if ls "$(dirname "$ROOT")"/*/spannercg.json >/dev/null 2>&1 && bin=$(readlink -f "$(command -v spannercg)") &&
    block=$(node -e 'process.stdout.write(require(process.argv[1]).SPANNERCG_INSTRUCTIONS_BLOCK)' \
      "$(dirname "$bin")/../installer/instructions-template.js" 2>/dev/null); then
    printf '\n%s\n' "${block//\`spannercg /\`$ROOT/cloud/codegraph.sh }"
  fi
} > "$f"
