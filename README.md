# loadout

Agent skills, ways of working and standing rules.
It is a [Claude Code](https://code.claude.com) plugin marketplace, and a setup for Claude Code on the web.

## What's inside

| Plugin | Holds | For |
|---|---|---|
| `loadout` | the skills in [`skills/`](skills/), and the review agents in [`agents/`](agents/) | any machine |
| `cloud` | `autopilot`, `image-cache`, and session hooks | [Claude Code on the web](cloud/README.md) |

- [`RULES.md`](RULES.md): standing rules for an agent in any repo.
- [`FEEDBACK.md`](FEEDBACK.md): rules that write back to this repo. Leave them out where that is not wanted.
- [`ways/`](ways/README.md): ways of working a repo can adopt.

The skills use the [Agent Skills](https://agentskills.io) format, so other agents can read `skills/` as it is.

## Install

**Claude Code**, every skill:

```bash
claude plugin marketplace add <owner>/loadout
claude plugin install loadout@loadout
```

Run `claude plugin marketplace update loadout` to get the latest.

**Any agent, picked skills.** These commands copy only the skills you name. They add no hooks or settings.

```bash
npx skills add <owner>/loadout --skill pr --skill issue -a github-copilot -g
gh skill install <owner>/loadout pr --agent github-copilot --scope user
```

- `npx skills` needs Node 22.20+. Update with `npx skills update`.
- `gh skill` needs GitHub CLI 2.90+. Update with `gh skill update`.
- Install a skill one way only. Two installs load it twice.
- `autopilot` and `image-cache` are for Claude Code on the web. Skip them elsewhere.

**Rules** are imported, not installed. Clone the repo. Add `@<clone>/RULES.md` to `~/.claude/CLAUDE.md`. Add `@<clone>/FEEDBACK.md` only where that fits.

**Claude Code on the web:** see [`cloud/README.md`](cloud/README.md).

## Skills from elsewhere

Some skills come from other repos. Their frontmatter names the source, and the licence sits beside them.
`bin/check-upstream` lists new upstream commits. It never applies them.

## Contributing

Send changes as pull requests. [`AGENTS.md`](AGENTS.md) lists the conventions and checks.

## License

[MIT](LICENSE), except where a skill's own licence file says otherwise.
