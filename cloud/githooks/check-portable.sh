#!/usr/bin/env bash
# Fails when a repo's content names its GitHub owner literally; code and docs take <owner>/<repo> from the origin remote.
# Checks the staged added lines by default, every tracked file with --all. Ledgers, changelogs and lockfiles are skipped.
# A deliberate literal is the owner's to commit by hand past this hook; an agent asks them instead.
# Usage: cloud/githooks/check-portable.sh [--all] [repo-dir]   (repo-dir defaults to the current directory)
set -euo pipefail
all=0
[ "${1:-}" = --all ] && { all=1; shift; }
cd "$(git -C "${1:-.}" rev-parse --show-toplevel)"

owner=$(git remote get-url origin 2>/dev/null | sed -nE 's#.*github\.com[:/]([^/]+)/.*#\1#p' || true)
# --all is an audit, so it fails without an owner to look for; a commit in a repo that is not on GitHub goes through.
[ -n "$owner" ] || { echo "check-portable: no GitHub origin remote, so the owner's name was NOT checked" >&2; exit "$all"; }
history=(':(exclude,glob)**/LEDGER.md' ':(exclude,glob)**/ledger.d/**' ':(exclude,glob)**/CHANGELOG*'
  ':(exclude,glob)**/*.lock' ':(exclude,glob)**/package-lock.json' ':(exclude,glob)**/pnpm-lock.yaml')

if [ "$all" = 1 ]; then
  hits=$(git grep -nIiwF -e "$owner" -- . "${history[@]}" || true)
  scope="$(git ls-files -- . "${history[@]}" | wc -l) tracked files"
else
  # Added lines of the staged diff as file:line:text; a login has no regex metacharacters.
  hits=$(git diff --cached -U0 --no-color --no-ext-diff --diff-filter=ACMR -- . "${history[@]}" |
    awk -v o="$(printf '%s' "$owner" | tr '[:upper:]' '[:lower:]')" '
      /^\+\+\+ / { f = substr($0, 7); next }
      /^@@ /     { split($3, a, ","); n = substr(a[1], 2) + 0; next }
      /^\+/      { l = substr($0, 2)
                   if (tolower(l) ~ ("(^|[^[:alnum:]_])" o "([^[:alnum:]_]|$)")) print f ":" n ": " l
                   n++ }')
  scope="the staged changes"
fi

if [ -n "$hits" ]; then
  printf '%s\n' "$hits"
  echo "check-portable: name the owner through the origin remote (git remote get-url origin) or link the tracker relatively (../../issues)." >&2
  exit 1
fi
echo "check-portable: $scope, no literal owner"
