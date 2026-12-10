#!/usr/bin/env bash
# claim.sh <issue> [--wake <id>] [--session <url>] [--dry-run]: the skill's claim step.
# Labels the issue `agent:claimed`, comments the claim, then re-reads: an earlier live claim of another wake wins
# (same minute: the lower comment id), and this run deletes only its own comment; the label stays for that wake.
# A claim lapses 3 hours after its latest `claimed` or `still on it` comment, or at a handoff comment
# (a line starting `handoff`, `## Handoff` or `🤖 Handoff`).
# A label whose comment cannot be confirmed is taken back, unless another wake's live claim holds it.
# Exit 0: claimed (prints the wake id); 2: another wake holds it (prints its id); 1: usage or API error.
set -euo pipefail
# shellcheck source=lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

set_dry_run "$@"
mapfile -d '' -t ARGS < <(strip_dry_run "$@")
ISSUE="" WAKE_ID="${WAKE_ID:-}" SESSION="${AUTOPILOT_SESSION_URL:-}"
i=0
while [ $i -lt ${#ARGS[@]} ]; do
  case "${ARGS[$i]}" in
    --wake) i=$((i + 1)); WAKE_ID="${ARGS[$i]}" ;;
    --session) i=$((i + 1)); SESSION="${ARGS[$i]}" ;;
    *) ISSUE="${ARGS[$i]}" ;;
  esac
  i=$((i + 1))
done
[[ "$ISSUE" =~ ^[0-9]+$ ]] || die "usage: claim.sh <issue> [--wake <id>] [--session <url>] [--dry-run]"
[ -n "$WAKE_ID" ] || WAKE_ID="$(new_wake_id)"

# The live claim among the issue's comments: "<timestamp> <wake id> <comment id>" or nothing.
# shellcheck disable=SC2016  # jq program
live_claim() {
  gh_get "repos/$REPO/issues/$ISSUE/comments?per_page=100" --jq '
    reduce .[] as $c (null;
      if ($c.body | test("^(🤖 )?(claimed|still on it) [0-9T:Z-]+ [0-9a-f]+"; "m")) then
        ($c.body | capture("^(?:🤖 )?(?:claimed|still on it) (?<ts>[0-9T:Z-]+) (?<id>[0-9a-f]+)"; "m")) + {cid: $c.id}
      elif ($c.body | test("^(🤖 |## )?handoff"; "im")) then null
      else . end)
    | if . then "\(.ts) \(.id) \(.cid)" else empty end'
}

is_live() { [ "$(age_s "$1")" -lt 10800 ]; }

existing="$(live_claim)"   # a failed read stops here: never claim blind
ours=0   # this wake already holds a live claim, so its label is not this run's to take back
if [ -n "$existing" ]; then
  read -r ts id _ <<<"$existing"
  if is_live "$ts" && [ "$id" != "$WAKE_ID" ]; then
    echo "held by $id since $ts" >&2; echo "$id"; exit 2
  fi
  is_live "$ts" && ours=1
fi

# A label without its comment is a claim nobody can see: take it back, unless a live claim now holds it.
unclaim() {
  local held hts hid
  held="$(live_claim)" || held=""
  read -r hts hid _ <<<"$held"
  if [ "$ours" = 0 ] && ! { [ -n "$hid" ] && [ "$hid" != "$WAKE_ID" ] && is_live "$hts"; }; then
    gh_write -X DELETE "repos/$REPO/issues/$ISSUE/labels/agent:claimed" >/dev/null \
      || echo "error: agent:claimed is left on #$ISSUE without a claim comment; remove it" >&2
  fi
  die "$1"
}
gh_write -X POST "repos/$REPO/issues/$ISSUE/labels" -f 'labels[]=agent:claimed' >/dev/null \
  || unclaim "could not label #$ISSUE"
stamp="$(now)"
mine="$(gh_write -X POST "repos/$REPO/issues/$ISSUE/comments" -f "body=🤖 claimed $stamp $WAKE_ID${SESSION:+ $SESSION}$FOOTER" --jq '.id')" || mine=""
[ "$DRY_RUN" = 1 ] && { echo "$WAKE_ID"; exit 0; }
if ! [[ "$mine" =~ ^[0-9]+$ ]]; then   # the POST may have landed although its answer was lost
  mine="$(gh_get "repos/$REPO/issues/$ISSUE/comments?per_page=100" \
    --jq "[.[] | select(.body | startswith(\"🤖 claimed $stamp $WAKE_ID\")) | .id] | last // empty")" || mine=""
  [[ "$mine" =~ ^[0-9]+$ ]] || unclaim "the claim comment on #$ISSUE failed; nothing claimed (rerun the claim)"
fi

# Only claims after the latest handoff compete.
# shellcheck disable=SC2016  # jq program
winner="$(gh_get "repos/$REPO/issues/$ISSUE/comments?per_page=100" --jq '
  reduce .[] as $c ([];
    if ($c.body | test("^(🤖 )?claimed [0-9T:Z-]+ [0-9a-f]+"; "m")) then
      . + [($c.body | capture("^(?:🤖 )?claimed (?<ts>[0-9T:Z-]+) (?<id>[0-9a-f]+)"; "m")) + {cid: $c.id}]
    elif ($c.body | test("^(🤖 |## )?handoff"; "im")) then []
    else . end)
  | sort_by(.ts, .cid) | .[0] // empty | "\(.ts) \(.id) \(.cid)"')"
read -r wts wid _ <<<"${winner:-}"
if [ -n "${wid:-}" ] && [ "$wid" != "$WAKE_ID" ] && is_live "$wts"; then
  gh_write -X DELETE "repos/$REPO/issues/comments/$mine" >/dev/null
  echo "yielded to $wid (claimed $wts)" >&2; echo "$wid"; exit 2
fi
echo "claimed #$ISSUE $stamp $WAKE_ID" >&2
echo "$WAKE_ID"
