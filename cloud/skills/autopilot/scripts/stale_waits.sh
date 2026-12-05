#!/usr/bin/env bash
# stale_waits.sh: lists the open issues and PRs whose waiting label (`needs-owner`, `blocked`,
# `blocked: <what>`: the skill's § Labels) something answered after it went on. It reads only.
# An item is listed when the newest of these is an answer:
#   waiting: the last time one of its waiting labels went on; a `🤖` comment of owner input (a packet,
#            a reason, a note) that is not a relay;
#   answer:  a comment of owner input without `🤖` (the owner's own words); a relay of their answer, a
#            comment opening `🤖 Owner's answer` (`The owner's answer`, bold or not, too); for a
#            `blocked` label, the close of its last open blocker (GitHub's blocked_by relation).
# Owner input is a comment whose author_association is OWNER, MEMBER or COLLABORATOR; anyone else's
# counts as neither. A listed item that still waits gets a `🤖` comment naming what on, which is newer
# than the answer and so takes it off the list.
# A `blocked` label's other reasons (the issue body's `Blocked by`, an outside party) are not read: the
# rule that whoever does what a label waits for removes it (`RULES.md`) covers them.
# Prints `[PR ]#<n> (<labels>) answered? <the answer> at <time>, after the label went on at <time>` per item.
# Exit 0, listed or not; 1 when a read fails.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

[ $# -eq 0 ] || die "usage: stale_waits.sh (no arguments)"
WAITING='^(needs-owner|blocked(:.*)?)$'

# Every page of a list endpoint as one JSON array, paged by hand (`--paginate` follows links proxies refuse).
all_pages() {
  local sep='?' acc='[]' got page
  [[ "$1" != *\?* ]] || sep='&'
  for page in $(seq 1 30); do
    if ! got="$(gh_get "$1${sep}per_page=100&page=$page")" || ! jq -e 'type == "array"' <<<"$got" >/dev/null; then
      die "could not read $1"
    fi
    acc="$(jq -cs 'add' <<<"$acc$got")"
    [ "$(jq length <<<"$got")" -ge 100 ] || { printf '%s\n' "$acc"; return 0; }
  done
  die "$1 has more than 30 pages"
}

open="$(all_pages "repos/$REPO/issues?state=open")"
# shellcheck disable=SC2016  # jq program
items="$(jq -c --arg w "$WAITING" '.[]
  | {n: .number, created: .created_at, pr: (.pull_request != null),
     labels: [.labels[].name | select(test($w; "i"))]}
  | select(.labels != [])' <<<"$open")"

while IFS= read -r item; do
  [ -n "$item" ] || continue
  n="$(jq -r .n <<<"$item")"
  events="$(all_pages "repos/$REPO/issues/$n/events")"
  # shellcheck disable=SC2016  # jq program
  since="$(jq -r --argjson item "$item" '
    [.[] | select(.event == "labeled" and (.label.name as $l | $item.labels | index([$l]))) | .created_at]
    | max // $item.created' <<<"$events")"
  comments="$(all_pages "repos/$REPO/issues/$n/comments?since=$since")"
  blockers='[]'
  if jq -e 'any(.labels[]; test("^blocked"; "i"))' <<<"$item" >/dev/null; then
    blockers="$(all_pages "repos/$REPO/issues/$n/dependencies/blocked_by")"
  fi
  # shellcheck disable=SC2016  # jq programs
  jq -rn --argjson item "$item" --arg since "$since" --argjson comments "$comments" --argjson blockers "$blockers" '
    [{t: $since, answer: false}]
    + [$comments[] | select(.created_at > $since and (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")))
       | (.body // "" | sub("^\\s+"; "")) as $b
       | if ($b | test("^🤖\\s*(\\*\\*)?(the )?owner[\u0027\u2019]s answer"; "i")) then {t: .created_at, answer: true, what: "a 🤖 Owner\u0027s answer relay"}
         elif ($b | startswith("🤖")) then {t: .created_at, answer: false}
         else {t: .created_at, answer: true, what: "the owner\u0027s own comment"} end]
    + (if ($blockers | length) > 0 and all($blockers[]; .state == "closed")
       then [$blockers | max_by(.closed_at) | {t: .closed_at, answer: true, what: "the close of its last open blocker #\(.number)"}]
       else [] end)
    | sort_by(.t, (if .answer then 0 else 1 end)) | last
    | select(.answer)
    | "\(if $item.pr then "PR " else "" end)#\($item.n) (\($item.labels | join(", "))) answered? \(.what) at \(.t), after the label went on at \($since)"'
done <<<"$items"
