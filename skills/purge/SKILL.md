---
name: purge
description: "Use when the owner asks to purge, prune or cut redundancy or bloat in a repo, whatever the target: tests, docs, comments and docstrings, build and config files, checks and guards."
---

# Purge

A purge removes what costs more than it gives, keeps what someone would miss, and shows what was lost on purpose.
One purge takes one target the owner named (a kind of thing, such as tests or docs, or an area of the repo) and lands as one PR.
Every candidate answers one question: **who would notice if this were gone, and how?**

## Steps

1. **Measure the cost.** Measure what the owner pays for the target, per file so the heavy few show: run time per test and per file; reading load (lines, words, the longest files and lines); counts (cases, targets, flags, dependencies).
   Done when the baseline is written in a scratch file the PR body will quote, every check already failing included.
2. **Mark what stays** in a stay-file (in the scratchpad) that every worker reads:
   - **Stage:** what the repo is, from its own instructions or the owner's words, a lab or prototype or something people depend on; it decides which way a doubt falls.
   - **Promises:** every sentence that says something is checked, proven, tested, enforced or guaranteed (guardrail lines, rule files, control catalogues, design docs, any line citing a test or naming an enforcer), copied whole, with the tests, rows and checks that prove it.
     A promise and its proof travel together: both stay, or both go in one change and onto the lost-on-purpose list by name (the sentence and its proof).
     Workers get the whole sentence, since a worker given only a cited test name keeps that test and cuts the rows and sibling tests the sentence relies on.
     A guardrail's own line, any guard a guardrail or rule line names, and any guard against a deliberate cheat stay: cutting one, with its tests and its claim, is an option for the owner in the report.
   - **Lessons:** a test or check born of a mistake someone hit in a real run; its history shows it (`git log --follow` on its file: the commit that added it fixes something seen in use).
   - Whatever the owner named.
   Done when the stage line is written, every promise touching the target (search for the words above and for the target's file names) is in the file with its proof, and every lesson and owner-named item in the target is listed.
3. **Look where redundancy pools.** [`POOLS.md`](POOLS.md) names the places agents were seen to pile things up, each with its tell and what makes a keeper; look there harder, and anywhere else the redundancy lives.
   A pool is a place to look, never a verdict: each candidate still answers the question.
   For a test, break what it guards and see whether another test goes red.
   For prose, ask whether its reader would act wrongly without it, and whether another place already says it.
   Done when each candidate has one line: what it is, who would notice, and the evidence.
4. **Cut whole chains:** a test with the helpers, fixtures and constants only it used; a promise with its proof; a section with the links to it.
   Rewrite a document that is mostly sediment in one pass rather than trim it sentence by sentence.
   Each change removes or condenses: names, behaviour and every kept check stay as they were.
   For a large target, fan out over disjoint files by the `delegating` skill: each worker gets the stay-file, its files, [`POOLS.md`](POOLS.md) and the question, does steps 3 and 4 on its files, and reports each cut with its reason.
   A cheaper model serves when the owner asks for one, since step 5 checks every worker.
   Done when every candidate is cut or kept, each cut with its reason, and every worker's branch is merged.
5. **Prove** on the merged result:
   - Run the repo's full gate; fewer tests in one process can expose an order-dependent test, which gets fixed and stays.
   - Re-read every stay-file entry against what is left: each promise still has its proof and each lesson and owner-named item is still there, or it is on the lost-on-purpose list.
   - Read a sample of each worker's cuts against the question; a wrong cut goes back in and widens that worker's sample.
   - For each cut test of something kept, break the thing and watch another test go red, or put the test on the lost-on-purpose list.
   Done when the gate is green, every stay-file entry is present or on the lost-on-purpose list (a promise with its proof), every sample holds, and every cut test of a kept thing is shown covered or listed.
6. **Report** in the PR body, by the `pr` skill: re-measure as in step 1 and show before and after; what went, by pool, with one example each; what stayed and why; the **lost on purpose** list for the owner's veto; the options only the owner decides (a guardrail's line, a guard a guardrail or rule line names, a guard against a deliberate cheat).
   A real bug found on the way is filed by the `issue` skill.
   Done when the PR body carries each of these and every bug found has its issue.
