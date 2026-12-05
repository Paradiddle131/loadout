#!/usr/bin/env bash
# stale_waits.sh: lists the open issues and PRs carrying a waiting label (`needs-owner`, `blocked`,
# `blocked: <what>`: the skill's § Labels), with when each last changed. It reads one list and writes
# nothing; whoever reads the list opens each item and judges whether it still waits.
# Prints `[PR ]#<n> (<labels>) last changed <date>` per item, oldest change first; nothing when none.
# Exit 0, listed or not; 1 when the list cannot be read.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

[ $# -eq 0 ] || die "usage: stale_waits.sh (no arguments)"

# Every page, paged by hand (`--paginate` follows links proxies refuse).
open='[]'
for page in $(seq 1 30); do
  if ! got="$(gh_get "repos/$REPO/issues?state=open&per_page=100&page=$page")" || ! jq -e 'type == "array"' <<<"$got" >/dev/null; then
    die "could not read the open issues of $REPO"
  fi
  open="$(jq -cs 'add' <<<"$open$got")"
  [ "$(jq length <<<"$got")" -ge 100 ] || break
  [ "$page" -lt 30 ] || die "$REPO has more than 30 pages of open issues"
done

jq -r '[.[] | {n: .number, pr: (.pull_request != null), at: .updated_at[:10],
          labels: [.labels[].name | select(test("^(needs-owner|blocked(:.*)?)$"; "i"))]}
        | select(.labels != [])] | sort_by(.at) | .[]
  | "\(if .pr then "PR " else "" end)#\(.n) (\(.labels | join(", "))) last changed \(.at)"' <<<"$open"
