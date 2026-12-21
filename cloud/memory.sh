#!/bin/bash
# Writes ~/.claude/CLAUDE.md and the clones' parent's CLAUDE.md, importing this clone's RULES.md, FEEDBACK.md and
# cloud/CLAUDE.md: a project thread loads no ~/.claude/CLAUDE.md, but loads the folder it starts in, the clones' parent.
# Run by cloud/setup.sh and the session-start hook; the files are regenerated each time, so edit the sources.
# Usage: bash cloud/memory.sh
set -u
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
slug=$(git -C "$ROOT" remote get-url origin 2>/dev/null | sed -nE 's#.*github\.com[:/]([^/]+/[^/.]+)(\.git)?$#\1#p')
mark="<!-- Written by $ROOT/cloud/memory.sh; regenerated every session. -->"
mkdir -p ~/.claude
rm -f ~/.claude/CLAUDE.md # an older setup may have left a symlink into another clone
for f in ~/.claude/CLAUDE.md "$(dirname "$ROOT")/CLAUDE.md"; do
  [ ! -L "$f" ] || [ -e "$f" ] || rm -f "$f" # a dangling link: never write through it
  [ ! -e "$f" ] || head -1 "$f" | grep -q "^<!-- Written by .*/cloud/memory.sh;" || { echo "memory: $f is not ours; left as it is"; continue; }
  cat > "$f" <<MD
$mark
The collection of skills, ways and rules below is cloned at \`$ROOT\`${slug:+ (\`$slug\` on GitHub)}.

@$ROOT/RULES.md
@$ROOT/FEEDBACK.md
@$ROOT/cloud/CLAUDE.md
MD
done
