---
name: grilling
description: Grill the user relentlessly about a plan, decision, or idea. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
license: MIT
metadata:
  upstream: https://github.com/mattpocock/skills
  upstream-path: skills/productivity/grilling
  upstream-commit: 4ae2317ddb22b046e26455e4f9c9b3aaaf62212d
---

Interview the user until you both share one understanding of the plan.

Map the plan as a design tree. Each decision branches into the decisions that depend on it.

Ask in rounds.

- The frontier is every decision whose prerequisites are settled.
- Ask the whole frontier in one round. Number each question.
- Give a recommended answer for each question.
- Word each question so that "yes" accepts your recommendation.
- Then wait for the answers.

Format each question like this:

```
❓ **Q1** - **<question title>**: <question body>

➡️ <your recommended answer>
```

- A question that depends on an open question waits for a later round.
- Recompute the frontier after each round.

Facts come from a subagent. Decisions come from the user.
Never ask the user for a fact you can look up.
Do not wait on a running lookup. Ask the rest of the frontier.

Done when the frontier is empty. Do not act until the user confirms shared understanding.
