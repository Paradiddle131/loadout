# Claude Code on the web

Conditions every cloud session meets, whatever the repo; not incidents to report.
A new condition goes here only after a real call confirms it, as one line.
An unattended run follows its routine prompt and the target repo's `docs/agents/autopilot.md` (the `autopilot` skill).

**Setup**
- No `~/.claude/cloud-target` means setup did not run: run `bash <clone>/cloud/setup.sh <target-repo>` before other work, and tell the owner in the handoff.
- A scheduled task that starts fresh sessions gets no repositories: its prompt must `add_repo` both repos, clone them and run the setup itself.
- A project thread runs none of this kit's hooks, so nothing saves its unpushed work. There `gh`, `gcloud`, `bq` and `gsutil` are shims that run the guards.
- A session with several repos starts in `/home/user` and skips their hooks and settings: `cd` into the target, and read its `CLAUDE.md` if it is not in your context yet.

**GitHub**
- REST only: `gh pr` and `gh issue` fail (GraphQL is refused). Use `gh api`, paging by hand with `&page=N`: `--paginate` can stop early without an error.
- `gh api ... -F body=@file.md` (capital `F`) reads the file.
- `gh auth status` can report a failed login while `gh api` works.
- Agent writes go out under the owner's account; a bot comment starts with `🤖`.
- Write only to the owner's repos. An upstream bug goes in the owner's issue as a draft.
- Commit statuses are refused, so gates and review records are PR comments (the `review` skill).
- Merge with the autopilot's `merge.sh`, or a GitHub MCP merge tool that names `expectedHeadSha`. The merge guard (`cloud/hooks/merge-guard.py`) refuses a Bash command that mentions `pr merge`, `pulls/<n>/merge`, `--no-verify` or `hooksPath=`: search with Grep, write such text with the Write tool, commit with `git commit -F <file>`.
- Actions runs a repo's push and PR workflows; where none runs every gate, run the fast gates in the session.

**Network**
- A blocked host answers `403` with `x-deny-reason: host_not_allowed`. Only the user can change the allowlist; say so in the handoff.
- The proxy decodes `%2F` in paths: keep Cloud Storage object names slash-free, or use the XML path.
- API keys may arrive as proxy-injected headers with a placeholder env var. Do not replace it.
- Where the proxy injects a credential, it replaces your own `Authorization` header: prove an identity by what the service reports.

**GCP** (`$GCP_PROJECT` set; `cloud/gcp/README.md`)
- An attached project is a $0.00 lab unless the repo says otherwise: Always Free services in their free-tier regions. Any cost above zero stops GCP work and goes first in the handoff.
- The guard (`cloud/gcp/guard.py`) refuses what moves a spend fence or creates a paid resource. Take the refusal as the answer; never route around it.
- Check a permission with `testIamPermissions`, never by trying the action.
- Dry-run a query first and keep `maximum_bytes_billed` on every job. No streaming inserts.

**Tools and turns**
- Docker, an image build or kind: the `image-cache` skill holds what differs here.
- Run subagents in the foreground, or do not end the turn while one runs.
- Write timestamps from `date -u +%FT%H:%MZ`, never estimated.
- A usage limit can end a session mid-work: push each branch after every commit. The save-work hook pushes unsaved work to `claude/wip/<branch>-<session>`; a resuming session checks `git ls-remote origin 'refs/heads/claude/wip/*'` first.
- Where a stop hook asks for a commit on a dirty tree, `git stash -u` before ending a turn that lands nothing.
- OpenRouter: free models only (ids ending `:free`), unless the repo's guardrails name a paid one. A spent free quota means wait or report the gap.
