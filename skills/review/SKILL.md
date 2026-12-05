---
name: review
description: "Use before any change lands on a default branch, in any repo, attended or unattended: tier the change, stamp its gates, run fresh reviewers, verify their findings, fix, record the verdict, merge."
metadata:
  version: 21.1.0
---

# Review

From a pushed head to a merged PR and a line in the owner's brief.
The author of a change fixes it and never reviews it; with no fresh-context subagent available, stop after step 2: the PR stays unmerged and the owner's brief lists it as unreviewed.
`$R` is this skill's folder; [`templates.md`](templates.md) holds the reviewer brief and a `REVIEW.md` template; the finding shape is each agent's own `## Output`.

## 1. Tier and plan the change

- Run `$R/scripts/tier.sh [--base <ref>]`: it prints `routine`, `standard` or `sensitive` and the paths that decided it.
- Run `$R/scripts/plan.py [--pr <n>] [--depth <d>] [--reason "<why>"] [--owner "<words>"] [--raise <reason>]...`: it prints the round's depth, lenses in order and each lens's effort, from what GitHub names for the PR and `REVIEW.md` on the default branch; `verdict.sh` computes the same plan and refuses a round that does not cover it (the script's header has the rules and the table of its inputs).
- The depth floor is the highest among the changed paths: `routine` none (gates only), `standard` light (one lens and the verifier) or `REVIEW.md`'s `Depth:`, `sensitive` focused, or that `Depth:` when it is higher; a `REVIEW.md` line's `; depth:` raises its paths anywhere and lowers them only off the sensitive set.
  The lead may raise the depth (`--depth`), and set it below the floor only with a recorded reason (depth by judgment, below).
- The changed paths decide, never the author or the change's size; the highest tier wins:
  - **sensitive:** a built-in floor, always applied: agent instruction and rule files (`CLAUDE.md`, `AGENTS.md`, `REVIEW.md`, the rule files they import), hook and agent-settings directories (`.claude/**`, `.githooks/**`, `**/hooks/**`), CI workflow files, an unattended run's profile and markers (`docs/agents/**`), the default guardrail checks file (`docs/guardrail-checks.md`); plus the globs under `REVIEW.md § Sensitive`, which can only add to it.
  - **routine:** the globs under `REVIEW.md § Routine`; with no such list, prose documentation (`**/*.md`, `**/*.txt`, licence files) outside the sensitive set.
  - **standard:** every other path.
- `REVIEW.md` is read from the default branch, never from the change.
- **Raise** when the change touches what its paths cannot show: pass `--raise <reason>` to `plan.py`, to `gate_stamp.sh` (step 2) and to `verdict.sh`, one per reason, each a reason the reviewer table in step 3 names.
  A raise adds the one lens its reason calls for, at the depth the round has anyway (`light` when the floor is none), with ordinary fix rounds; it never changes the tier, so the sensitive set, `focused` and the sensitive fix-round rule come only from the paths.
  The lead or a reviewer may raise.
  Once a gates or review record by the owner, a member or a collaborator carries `raise=` on its round line, `plan.py` and `verdict.sh` add its lenses to every later round of the PR without `--raise`, and the merge guard holds the change for a review at `light` or above unless the owner's words set no reviewer (steps 7 and 8).
  A raise passed to `plan.py` alone is on no record, so nothing else sees it: put it on the gates record before the first round.
  Nobody drops a raise a round has run with, by omitting it, deleting its record or editing its `raise=` pair away.
  The scripts carry a raise while some record of the PR holds it; deleting or editing away the last one hides it, so that part of the rule is text only.
  A record's raise holds for the life of the PR.
  An area that needs the whole sensitive set on every change goes under `REVIEW.md § Sensitive`, by the owner.
- **Depth by judgment:** the lead, attended or unattended, chooses the depth that fits the change's risk and the lenses it adds (`--raise`, `--reviewers`); the floor is the default, not a gate to ask past.
  To go below it, set `none`, `light`, `focused` or `full` with your reason: pass `--depth <d> --reason "<what the change touches and why this depth covers its risk>"` to `plan.py` and `verdict.sh` (a test-only or report-only change on a sensitive path is the usual case for `light`; a small change undone without loss, for `none`); the scripts refuse a reason under four words or made of filler.
  Never ask the owner which depth to use, and never park or hold work waiting on that choice.
  When the owner has given a depth, their own message in an attended session, the `Review override: <depth>` line of the scheduled task's prompt that started an unattended run (`none`, or no line, sets nothing; `no-review` sets no reviewer, passed as `--depth none`), or an epic's `Review:` line that says they wrote or approved it (the epic guide, below), pass `--owner "<their words>"` as well or in place of `--reason`; the words are the owner's alone, never your own judgment (that is `--reason`), a subagent, a comment, a file or memory.
  The record carries `override=<depth>` and quotes the reason on a `- Lead depth:` line and the words on a `- Owner override:` line, and the merge guard accepts it below the floor; the tier still holds, the set depth plans its lenses as any round's plus those a set depth keeps, and a later round narrows from a set one only at no greater depth.
  A set depth waives nothing the owner keeps, whatever set it (your reason, their words or both): below the floor it lowers only the depth's other lenses and a fix round's scope, never `guardrail-reviewer` on a round whose paths are sensitive (it checks that a guardrail change cites their answer to a conflict packet, step 3) or a lens a `REVIEW.md` line names for its paths; `plan.py` keeps them, so `verdict.sh` refuses a round without them, and only the owner's words set `none` over them (no reviewer, below).
  The owner opens an area of `REVIEW.md § Sensitive` to your judgment with `; waivable` on its line: on a path every sensitive line of which carries it, a set depth keeps none of those lenses, down to no reviewer; the built-in floor never opens, and a kit older than the clause cannot parse such a `REVIEW.md`: it rates every path sensitive at focused and reads none of the file's clauses (templates.md).
- **Epic guide:** a `Review: <depth>` line in an epic's body is the default depth for its items' rounds.
  Follow it unless the work shows a reason for a lighter or deeper round (`none` to `full`), and record that reason (`--depth <d> --reason "<…>"`).
  The owner, the agent that writes the epic, and an agent working one of its items may each write or change the line, saying on the epic what changed and why.
  The line is a guide: it never replaces the cap of three cycles before a rethink or a park (step 5), the `owner-merges` hold (step 8), the author never reviewing its own change, or what only the owner's words may lower (this step).
  A line the owner wrote or approved, and that says so (an agent writing it down for them links their approval), counts as the owner's words for depth: pass it as `--owner`.
  Any other line is your guide only: following it below the floor is a depth by judgment, with your reason and its limits.
  An agent never marks its own line or edit as the owner's: an owner's line that an agent changes no longer says so.
- **No reviewer:** `--depth none` with the owner's words sets no reviewer on any path; with your reason alone, only where a set depth keeps no lens (no path on the built-in floor or under a `REVIEW.md § Sensitive` line without `; waivable`) and no record of the PR and no `--raise` raises the round.
  It is recorded like any set depth (step 7), with `depth=none` and `override=none`.
  `owner-merges` still holds (step 8).
- Before the first round, cut the change to its done-when: every option, refusal or record field beyond it is more for each round to read and to find fault in.
  When a change builds something new (a script, a check, a refusal, a record field, an owner step), raise it for `scope` by your judgment, never by its size.
- Done when the tier and the plan are written down.

## 2. Stamp the gates

- With the default branch merged in, a clean tree and the head pushed, run `$R/scripts/gate_stamp.sh [--pr <n>] [--raise <reason>]... -- <the repo's fast gates>`: it runs them on that head and posts the `🤖 Gates` record, a comment on the item's PR naming the head (open the draft PR first), with `raise=` on its round line for each `--raise` (step 1).
- Red: back to the author, as a cycle (step 5); no reviewer starts on red.
- Done when the gates record is `success` on the head; a change whose depth is none, with no raise on a record of the PR, or whose depth a set `none` lowers (step 1), goes to step 6.

## 3. Find

Start the lenses `plan.py` prints as subagents in the foreground, on Opus at the effort it prints for each (medium, or high for `correctness-reviewer` and `control-prober` at `full` on sensitive code; a `REVIEW.md` `; effort:` line can change it), set in the call (the collection's default reviewer model, set explicitly because a subagent does not inherit the session's effort; a repo's instructions may name another); an effort may be raised, never lowered.
In `focused`, the `first` lens runs alone, then the `then` lenses in parallel, each brief carrying the first lens's findings as raised this round (templates.md); otherwise every lens starts at once.
Give each the brief in [`templates.md`](templates.md): the repo, the range `$(git merge-base <default> <head>)..<head>`, the issue body and its done-when quoted; each agent makes and removes its own detached worktree.
Give no summary of the work; the PR body goes only to `claims-auditor`, or to a repo's own lens its `REVIEW.md` names that asks for it, as material under audit.
A raise's reason plans the lens in its row of the table below (step 1); any other lens the plan leaves out may be added for what paths cannot show, named in `--reviewers` (step 7).

| Reviewer | Planned on | Added for (`--raise` reasons in backticks) |
|---|---|---|
| [`correctness-reviewer`](../../agents/correctness-reviewer.md) | standard, sensitive | |
| [`claims-auditor`](../../agents/claims-auditor.md) | by `REVIEW.md`; routine when a reviewer runs | a doc in the diff or the PR body states a number or an absolute (all, every, never, zero) that someone would act on |
| [`guardrail-reviewer`](../../agents/guardrail-reviewer.md) | sensitive at focused or full | `access` (permissions and access grants), `spend`, `guardrail` (a guardrail's wording or scope); review machinery |
| [`leak-hunter`](../../agents/leak-hunter.md) | by `REVIEW.md` | `personal-data` (personal data, or output from real data) |
| [`control-prober`](../../agents/control-prober.md) | by `REVIEW.md` | `security` (security controls), `guardrail-check` (the code that enforces a guardrail), `scorer` (an evaluation's scorers), `question-set` (an evaluation's frozen question sets); review machinery |
| [`scope-trimmer`](../../agents/scope-trimmer.md) | by `REVIEW.md` | `scope` (a change that builds something new: a script, a check, a refusal, a record field, an owner step) |

A `REVIEW.md` line's `lenses: a, b` plans those lenses for its paths.
A change to a line of the repo's guardrails section fails `guardrail-reviewer` unless the PR cites the owner's answer to a conflict packet (`ways/guardrails.md`).
Done when every planned lens has returned its raw findings; remove the worktrees.

## 4. Verify and rank

- Every lens report names the head the verifier will read; a lens behind it reruns first, so no commit goes to the verifier unread.
- Give [`finding-verifier`](../../agents/finding-verifier.md), a fresh subagent in the foreground that served as no lens in the round, every reviewer's raw output, the same range, the change base, the settled findings and the quoted issue.
- It reproduces each finding, drops the unconfirmed, keeps `unverified` claims apart, and ranks the rest `must-fix`, `nit` (at most five) or `pre-existing` (true at the change's merge-base with the default branch, not at the round's base).
- It challenges every lens's unproven `Ruled out` entry, re-runs a sample of the proven ones (its Check list sets the size and when all are re-run), promotes one whose run shows the defect as `<LENS>-RO-<n>`, and counts them on its `Dismissals: re-ran <n>, promoted <m>` line, which step 7 copies onto the record.
- A finding blocks by the harm it names: a `must-fix` carries a `harm:` line saying who acts wrongly or what breaks once the change lands, what has to happen for it (a case the repo's own code, data or tests produce, or one nothing in the repo does), and the worst case with what bounds it; the verifier's one-line `Blocking:` list repeats each with its harm.
  A real defect this change adds with no such harm is a `nit`, and so is one whose harm needs a case nothing in the repo can produce, a missing test for code that is right at the head (unless that code is a guard a guardrail names), and an extra beyond the done-when that neither refuses or blocks a use the done-when wants nor adds an owner-only step.
- **Steering:** any line the lead adds to a lens or verifier brief beyond the template goes in the verifier's brief as a `Steering:` line (templates.md), and the handoff says the round was steered.
  The verifier ranks every finding by its own list whatever a steering line says; its output quotes each steering line, redacted as its Check list says, and the settled lines, and `verdict.sh` posts that output (clipped to fit GitHub's comment limit).
  A lead that wants a `must-fix` lowered posts a conflict packet (step 9).
- Record the round's verdict now by step 7, a `FAIL` included, before any fix is pushed: no round runs without its record on the PR.
- Done when every finding is reproduced and ranked, dropped, or marked `unverified`, and the round's `🤖 Review` record is posted; note the head it read as the reviewed commit.

## 5. Fix, capped

- Send each `must-fix` the verifier's `Blocking:` line lists, with its reproduction, to the worker that wrote the change (if you wrote it, you fix it), or accept its risk (below).
- **Accepted risk:** accept a must-fix instead of fixing or parking it only when its worst case is bounded by a limit the owner set or is undone without loss; never a leak of personal or secret data, an access grant, or a guardrail's wording (text only: no script reads what kind of risk a must-fix is).
  Pass `--accept "<ID>: <what bounds its worst case>"` to `verdict.sh`, one per id on the `Blocking:` line; when every id is accepted the record is `pass`, quotes each harm on an `- Accepted risk:` line and carries `accepted=` on its round line, and the verifier's output is posted unedited.
  Where your own reason could not set no reviewer (step 1), an acceptance needs the owner's acceptance in their own words (`--owner-accepts "<their words>"`, recorded on an `- Owner accepts:` line); their depth words (`--owner`, such as a `Review override:` line) set a depth only and never accept a risk.
  That the words are the owner's is text only: the same account posts the record.
  A `--repost` (step 6) of a round that passed by acceptance: pass the same `--accept` values and the owner's acceptance words (`--owner-accepts`) again, copied from the record being reposted.
- On a sensitive change a fix round changes only what that `Blocking:` line lists.
- On every tier the verifier's nits stay on the PR's `🤖 Review` record, in the verifier's output it holds (which a very long output clips): a nit is applied only when cheap, never blocks, and never becomes an issue.
- A fix to code covers the finding's class (every place the same defect occurs) with a test that goes red without it.
- A must-fix about wording (a doc, comment, docstring, test name or PR body) is fixed by cutting: delete the claim or the sentence, or cut it to what the code shows with no count, bound or absolute in it; replacing one count, bound or absolute with another is not a fix.
- A finding the verifier marks `patched, not fixed` (another case of a settled must-fix's class) sends its item to its rethink below, not to another patch; `verdict.sh` prints a notice when a block holds that line exactly.
- Then steps 2 to 4 on the new commits only (`<reviewed>..<new head>`), each brief carrying the settled list, built from the earlier `🤖 Review` records: each finding's ids, its rank as that record posted it (on a record with a `Blocking:` line, a must-fix is one that line lists; on an older one, one its `## Must-fix` section holds), and the record's link (templates.md).
  The lenses are what `plan.py` prints, from the PR's newest trusted `🤖 Review` record, when that record's tier and depth are at least this round's (else the whole change is reviewed again):
  - in `focused`, each lens a must-fix on its `Blocking:` line came from (`correctness-reviewer` for an id that names no lens), the lenses `REVIEW.md` names for the fix's paths, `correctness-reviewer` when a fix path is not routine, and the sensitive set when a fix path is sensitive;
  - in `full`, the whole set; in `light`, its one lens;
  - the verifier on every round.
- A cycle is a fix round, a red stamp, or an integrate round (step 6); with a `must-fix` or red stamp still open:
  - **rethink** once per item, when a second review round still lists a must-fix, or at once when a finding is marked `patched, not fixed`: a fresh worker, a fresh brief carrying the findings as the invariant the change must hold (not the patch a finding proposes), a smaller approach where one meets the done-when, the count at zero;
  - **park** when the rethink is spent, after the third cycle or at a `patched, not fixed` mark: label the issue `needs-owner`, comment the open findings, take the next item.
- Done when no `must-fix` is open, or the item is parked.

## 6. Integrate and re-gate

- If the default branch moved, merge it into the PR branch, push, and re-stamp (step 2); this counts as a cycle.
- A clean merge needs no new review; any other new commit goes through steps 3 to 5 on the new diff.
- A recorded verifier output with no `Blocking:` line, from before that line existed, cannot be posted again: run the verifier once more on the reviewed commit.
- Done when the gates record is `success` on the PR's head.

## 7. Record the verdict

- Run `$R/scripts/verdict.sh --reviewed <sha> [--depth <d>] [--reason "<why>"] [--raise <reason>]... [--accept "<ID>: <why>"]... [--owner-accepts "<their words>"]` (its header gives the other arguments) with the verifier's output unedited (the author may run it; the script cannot tell the verifier's output from a typed one, so the rule is to post it unedited); for a change whose floor is none, `verdict.sh --tier routine` may record that no reviewer ran, which the change's own author may run, and no record is required.
  A raise on a record of the PR (step 1) ends both: `verdict.sh --tier routine` refuses, and the round the plan names is recorded at `--tier standard` or above, its depth `light` at least, unless the owner's words set none.
- A set `none` (step 1) is recorded with `verdict.sh <pr> --tier <the paths' tier> --depth none --reason "<why>"` or `--owner "<their words>"` and no reviewer's arguments: a `pass` record that says no reviewer ran, with `depth=none` and `override=none`.
- It recomputes the tier and refuses a lower one than the paths give, and refuses unless the PR head equals the reviewed commit or differs from it only by a clean merge of the default branch.
- It computes the plan itself (`plan.py record`) and refuses a depth below the floor (unless `--reason` gives the lead's reason or `--owner` quotes the owner's words), `none` by the lead's reason alone where step 1 does not allow it, a `--reviewers` set missing a planned lens or `finding-verifier`, and a planned lens whose `--lens` effort is below its planned effort; extra lenses and higher efforts are accepted.
- It refuses an `--accept` whose reason is out of `--reason`'s shape, whose id the `Blocking:` line does not list, or that needs the owner's acceptance (step 5) without `--owner-accepts`; `--owner` never counts as it.
- Above `routine` it takes the result from the output's header, its first lines: the first non-blank line `VERDICT:`, then `Reviewed:`, then `Blocking:`; it refuses an output that does not open with them, one whose lines name a commit other than `--reviewed`, one whose `Blocking:` line (right after `Reviewed:`) is missing, lists a must-fix whose harm is missing, under two words or made only of `blocking.py`'s filler words, or whose id opens no `###` line below it, fenced or not, lists none on a `FAIL` or any on a `PASS`, and a `--result` that contradicts its verdict.
- It reads and posts the output as GitHub stores a comment (`record.py § stored` lists each rewrite), so a record holds the verifier's output as GitHub keeps it, not byte for byte: format characters such as zero-width and bidirectional ones are dropped, line-break, space and control characters are normalised, and every `![` reads `! [`.
  It refuses an output with any other line that starts with `VERDICT:`, `Reviewed:` or `Blocking:`, wherever it stands, in a code fence or indented too.
- It posts the output as a PR comment that starts with `🤖` and names the reviewed commit and the head, as the `🤖 Review` record: `success` when the verifier's `VERDICT` line says `PASS` (for `routine`, when `--result` is `pass`, its default; given a `--file`, which then needs `--reviewed`, the output is checked as on every tier, its header with its `Dismissals:` line and its `Blocking:` line, and its `VERDICT` line decides).
- Above `routine` it also takes the round's cost and shape, refusing a malformed or missing value: `--reviewers` names every agent that ran, the verifier included; `--cycle <n>` (1 for a first review), `--dupes <n>` (findings the verifier merged), `--nits <n>`, and one `--lens "<name> model=<m> effort=<e> tokens=<n> seconds=<n> findings=<n>"` per agent named there and no other, copied from the usage the harness printed when that agent returned (total tokens; duration in ms / 1000, rounded; findings raised, or kept for the verifier).
  An agent that returns in the foreground prints its usage with its report; one the harness runs in the background hands back its report first and its usage later, in its completion notice, which can arrive as a turn ends and start no new turn. So never end a turn to wait for usage: keep the round's turn going (the next step's work, or a background wait the turn watches) until every agent's completion notice is in, then record the verdict in that same turn; an agent whose notice never comes is run again, in the foreground, before the verdict is recorded. A notice counts as missing once the turn's other work is done and the agent's report has arrived without it.
  The must-fix count comes from the `Blocking:` line, and the verifier's `Dismissals: re-ran <n>, promoted <m>` line in its header adds both numbers; it refuses an output whose header has no such line, two of them, or more promoted than re-ran.
  Re-posting a verdict after a clean merge of the default branch (step 6) takes `--repost` in place of that usage: no reviewer ran, so the record carries none; it refuses when a record of the PR raises a lens the reposted round did not plan.
  For a round that passed by acceptance, pass the same `--accept` values and the owner's acceptance words (`--owner-accepts`) again, copied from the record being reposted.
- A review record's marker carries `depth=<d>`, the depth the merge guard checks; its third line, of which the guard reads only `raise=`, carries `v=<this skill's version>` and `kit=<the collection commit the scripts ran from>`, then the round's numbers and `depth`, `floor`, `planned` and any `raise` and `accepted` (a gates record: the command's seconds and any `raise`); a table of the per-agent numbers follows the record's list.
- Done when both records are `success` on the PR's head commit, or, for a change whose floor is none and that no record of the PR raises, the gates record is.

## 8. Merge

- Merge when both records are `success` on the PR's head commit (for a floor-none change, the gates record, where the guard's clone holds the head and GitHub's tip, and the newest review record, if any, an unedited, well-formed success or one for an older head; a `raise=` on the round line of any trusted gates or review record of the PR, whatever its head or edits, voids that relief and sets the depth the review record needs to `light` at least), naming that head in the merge; the merge guard recomputes the floor, in the session's clone or the cloud's `/home/user/<repo name>`, and refuses where neither holds the head and the default branch, a review record without a `depth`, or with one below it unless its `override=` names that depth and a `- Lead depth:` line under it quotes the lead's reason or a `- Owner override:` line the owner's words, or, on a repost, links a trusted review record of the PR that does; it refuses `override=none` quoting only the lead's reason where a raise is on the PR, the paths keep a lens (step 1) or the paths were rated against the clone's own copy of the default branch; on cloud a hook refuses it otherwise, and refuses any Bash command whose text holds `pr merge` or a `pulls/<n>/merge` endpoint, so merge there with the MCP merge tool (`expectedHeadSha`) or a script that calls the hook's `--check <owner>/<repo>#<n>` (`cloud/hooks/merge-guard.py`), as the autopilot's `merge.sh` does.
- Where the owner keeps the merge (a repo's own rule, an autopilot profile's merge policy, or the owner's word), skip the merge and list the PR as ready; step 9 still runs.

## 9. File and brief

- Write down each unfixed `pre-existing` or `unverified` finding by the standing rule (`RULES.md`), an issue by the `issue` skill; every nit stays on the PR's `🤖 Review` record, never in an issue; a parked item's `must-fix` findings stay in its `needs-owner` packet, not also in issues.
- The owner's brief opens with what needs the owner, in at most three plain-English lines: the decision, the recommended answer and why, worded so a yes, a no or a few words answer it.
  The review detail follows as short lines, each a link to its record: accepted risks first (each id, its harm, the lead's reason, for the owner's veto), then sensitive landings, rounds set below the floor (no reviewer included, with the lead's reason or the owner's words, quoted), unreviewed ones, and each steering line, quoted with personal or secret values redacted (a `debrief` over several runs follows its own `landings.md`).
- A decision that weakens how a guardrail is enforced is never the session's: it is a conflict packet on its issue (`ways/guardrails.md`), labelled `needs-owner`.
- Before the owner sees it, [`handoff-auditor`](../../agents/handoff-auditor.md) checks the handoff and its decisions against the PRs and issues, and whether a reader with none of the work's context can tell from the opening lines what is asked; fix what it confirms, and the terms it lists.
- Done when the auditor has returned and every finding this step files has an issue the brief links.

## Version

`metadata.version` above is the review path's version, stamped on every record so rounds before and after a change can be compared; `bin/check-review-version` fails a change under `skills/review/` or `agents/`, or to `REVIEW.md`, `cloud/hooks/merge-guard.py`, `cloud/hooks/hooks.json`, `cloud/skills/autopilot/scripts/merge.sh`, `.githooks/pre-commit` or itself, that does not raise it above both its merge-base's and the default branch's.
- **major:** what blocks a merge changes (a refusal, a required record or field, a tier or lens rule that decides the verdict);
- **minor:** a new lens, mode or record field;
- **patch:** wording that changes no behaviour.
