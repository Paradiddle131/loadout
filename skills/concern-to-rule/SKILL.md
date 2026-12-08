---
name: concern-to-rule
description: "Use when someone's concern about one piece of work should become a reusable rule in this collection, proven by a blind agent that applies it."
---

Use this when a reviewer's concern should become a collection rule.
A blind agent proves the rule works.

- **Teach:** turn the concern into generic rules.
- **Trial:** a blind agent gets the reviewer's words, the collection and the work. It fixes the work.

Each miss is the agent's lapse or a gap in the collection. Fix both.
Needs a subagent tool. Set up subagents with `delegating`. Use [BRIEFS.md](BRIEFS.md).

## Steps

1. **Before.** Screenshot the work as the reviewer sees it: the before set.
   - Write the concern twice: the reviewer's words, and your diagnosis.
   - Mark each sentence as a problem or a description.
   - Done when every sentence points at the before set.

2. **Research.** One subagent gets the research brief.
   - It drafts generic rules as uncommitted edits.
   - Test each rule on the full-size work.
   - Done when each part of the work has a rule, or a reason it has none.

3. **Teach.** Review the draft as the owner would.
   - Run every number the draft claims yourself.
   - Cut rules that overrule a reviewer-kept design or a collection choice.
   - Commit, open the PR with `pr`, and keep it open.
   - Done when the collection's checks pass on the branch.

4. **Trial.** A fresh subagent gets the trial brief.
   - Done when its report names each change and the rule behind it.

5. **Inspect.** Run the checks yourself on a frozen copy of the build.
   - Put before and trial side by side, at the same widths and themes.
   - Sort each miss by kind (lapse, missing rule, unclear rule, missing support) and home.
   - Judge by eye. Passing checks do not prove a good read.
   - Done when every miss has a kind and a home.

6. **Fix.** Fix the misses in the work. Fix the gaps on the teach branch.
   - Merge the teach PR only when the owner says so for this loop.
   - Done when the checks pass on the final build.

7. **Report.** Send the owner one message: previews, rules gained, misses by kind.

## Ground rules

- Going back is an outcome. If the trial reads worse, return to the before state.
- Blind means blind. The trial brief holds only the reviewer's words, the collection and the work.
- Both briefs send the agent through the skill's steps as written.
- Run long checks once per stage, in the background, on a frozen copy.
- Show every visible change to the reviewer after each stage.
