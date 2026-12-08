# Guardrails and defaults

How an owner's standing constraints are written, so agents keep them and still challenge them when evidence says so.

- **Guardrail:** a constraint the owner decides. Only the owner changes it. An agent should challenge it when evidence conflicts.
- **Default:** a current pick (a tool, a version, a pattern). An agent changes it in the PR that needs the change, with the reason in the architecture document.
- Guardrails live in `CLAUDE.md § Guardrails`, one line each: a checkable constraint and its reason. A wish ("keep it simple") is a default or nothing.
- Each line ends `(checked)` or `(checked in part)`, linked to the checks file that names its enforcers (`docs/guardrail-checks.md` by default), or `(text only)`.
- Changing an enforcer is not changing the guardrail, unless it lets through a case the checks caught.
- A guardrail changes only after the owner answers a conflict packet or asks for the change. The PR cites the answer and amends the line in place.

## Conflicts

A conflict is evidence that a guardrail blocks the better option, rests on a fact that changed, or clashes with another guardrail.

1. Stop the part the conflict touches.
2. Post a conflict packet on the issue and label it `needs-owner`.
3. Keep working on everything else.
4. Follow the owner's answer. When relaying it, quote their words; your own suggestions go under a separate heading.

Complying silently when evidence says the guardrail hurts is wrong. So is meeting its letter while defeating its purpose.

```markdown
**Guardrail conflict: <name>**
<name> says: <quote>.
Evidence: <the fact and its source>.
Conflict: <what the guardrail blocks or breaks>.
- **A.** Keep <name>: <what we do instead, and its cost>.
- **B.** Amend <name> to <new wording>: <cost, what it opens>.
**Recommendation:** <letter>, because <one line>.
Untouched by this: <what continues meanwhile>.
```

## Section template

```markdown
## Guardrails
The owner decides these; when evidence conflicts with one, post a conflict packet and keep working on the rest ([ways/guardrails.md](https://github.com/<owner>/<collection>/blob/main/ways/guardrails.md)).
- **<name>:** <the constraint>; <why>. ([checked](docs/guardrail-checks.md#<name>))
- **<name>:** <the constraint>; <why>. (text only)
```
