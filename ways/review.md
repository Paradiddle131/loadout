# Review before landing

How every change reaches the default branch, attended or unattended, so a flaw of judgement is caught before it lands, not after.
Green tests catch what a test was written for; the flaws that ship are leaked data, silently wrong numbers, false claims in docs, over-broad grants and checks that pass on nothing.
Only an independent reader who runs things finds those.

## One landing path

Every change takes it, an urgent one included; the [`review` skill](../skills/review/SKILL.md) is the procedure, and each stage names its step.

1. **Brief** (the [`delegating` skill](../skills/delegating/SKILL.md)): the author, the lead itself or a worker it briefs, gets the issue and its done-when, which every later stage checks against.
2. **Work in a worktree:** one item, one PR off the default branch; long work lands in slices, each its own PR, with no long-lived collecting branch.
3. **Gate stamp** (step 2): a record on the PR for a clean pushed head, because a typed test count is not evidence.
4. **Find** (steps 1 and 3): the changed paths and the repo's `REVIEW.md` set the tier and the depth floor (none, light, focused or full), never the author or the size of the change; a script plans the lenses and each one's effort from them, which the lead may raise (a change that builds something new adds the scope lens, by judgment), or set below the floor by its own judgment with a recorded reason, down to no reviewer where no lens is kept (a sensitive area only where the owner's `REVIEW.md` line says `waivable`; any path by the owner's words), never waiting on the owner for a depth; fresh reviewers, one lens each, get the diff and the quoted issue, never the author's summary, and verify by running things.
5. **Verify and rank** (step 4): a reviewer asked to find problems always finds something, so only a reproduced `must-fix` the verifier lists with the harm it names is acted on: who acts wrongly or what breaks, what has to happen for it, and the worst case with what bounds it; a harm nothing in the repo can produce is a nit.
6. **Fix, accept or cap** (step 5): the lead fixes a must-fix, or accepts its risk on the record when its worst case is bounded by a limit the owner set or is undone without loss (never a leak, an access grant or a guardrail's wording; the owner's words where a lens is kept); a wording must-fix is fixed by cutting the claim, never by another count.
   One cap counts fix rounds, red stamps and integrate rounds alike, so no item loops forever, and a cap ends an item, never the session.
   On every tier a nit stays on the PR's review record and never becomes an issue; on a sensitive change a fix round changes only the listed must-fix findings.
   A focused fix round reruns the lenses whose must-fix it answers, those `REVIEW.md` names for its paths, correctness-reviewer when a fix path is not routine, and the sensitive set when one is sensitive; a class found again after its fix, or a must-fix left after a second round, goes to a rethink, not another patch.
7. **Integrate and re-gate** (step 6): the review reads the head with the default branch merged in, so the verdict covers what will land.
8. **Verdict on record** (step 7): the verifier's raw output on the PR, naming the reviewed commit and the head, as a second record; the author never reviews its own change; it may post the verifier's output unedited, and its own verdict only where the script's depth floor is none or a depth set to none says no reviewer ran.
9. **Merge** (step 8): an agent merges only on both records (the gates record alone where its depth floor is none and the merge guard runs in a clone holding the head and GitHub's tip of the default branch; where the clone lacks that tip, fetch it, or on routine paths record `verdict.sh --tier routine`), and never a guardrail change without the owner's answer cited; where a repo's own rule keeps the merge with the owner, the path ends at the verdict, the PR listed as ready.
10. **Owner's brief** (step 9): it opens with what needs the owner in at most three plain lines, then links each accepted risk and each round below its floor; the lead is reviewed too, by a reader who checks the opening makes sense without the work's context; every unfixed `pre-existing` or `unverified` finding is an issue (a review's nits stay on its PR record; a parked item's must-fix findings stay in its packet); and a decision that weakens how a guardrail is enforced goes to the owner ([`guardrails.md`](guardrails.md)).
