# Claude Code on the web

Conditions of the cloud VM that every session meets, whatever the repo. They are not incidents to report.
A new condition goes here only after a real call confirms it, as one line.
An unattended run follows its routine prompt and the target repo's `docs/agents/autopilot.md` (the `autopilot` skill).

**Setup**
- The environment's Setup field runs `cloud/setup.sh <target-repo>` (the [README](README.md) has the line). The session-start hook reruns it when the clone changed since the snapshot.
- No `~/.claude/cloud-target` means setup did not run: run `bash <clone>/cloud/setup.sh <target-repo>` before other work, and tell the owner in the handoff.
- A scheduled task that starts fresh sessions gets no repositories: its prompt must `add_repo` both repos, clone them and run the setup itself.
- Skills, hooks and rules load in place from the clone, so each session reads the fresh version.
- A session with several repos starts in `/home/user` and skips their hooks and settings: `cd` into the target and read its `CLAUDE.md` yourself.
- A target repo's own tools go in its `docs/agents/cloud-setup.local.sh`, which the setup runs.
- Clones live at `/home/user/<repo>`; `$HOME` is `/root`. Install extra CLIs pinned in `~/.local/bin`.
- Snapshots keep files, not processes: `dockerd`, Postgres and Compose start fresh. The session-start hook starts `dockerd`.

**GitHub**
- REST only: `gh pr` and `gh issue` fail (GraphQL is refused). Use `gh api`, paging by hand with `&page=N`; `--paginate` and `search/` are refused.
- `gh api ... -F body=@file.md` (capital `F`) reads the file.
- `gh auth status` can report a failed login while `gh api` works.
- Draft to ready: the MCP `update_pull_request` with `draft: false`.
- Agent writes go out under the owner's account; a bot comment starts with `🤖`.
- Write only to the owner's repos. An upstream bug goes in the owner's issue as a draft.
- Commit statuses are refused, so gates and review records are PR comments (the `review` skill).
- Merge with the MCP merge tool naming `expectedHeadSha`, or the autopilot's `merge.sh`. The merge guard (`cloud/hooks/merge-guard.py`) refuses a Bash command that mentions `pr merge`, `pulls/<n>/merge`, `--no-verify` or `hooksPath=`: search with Grep, write such text with the Write tool, commit with `git commit -F <file>`.
- GitHub Actions does not run: run the fast gates in the session.

**Containers**
- Docker Hub rate-limits: `dockerd` pulls through `mirror.gcr.io`. Share heavy images through ghcr.io (the `image-cache` skill); plain `docker push` works there.
- `docker build` steps that reach PyPI or npm fail TLS: build with `--network host`, the proxy build args, and `/root/.ccr/ca-bundle.crt` as a BuildKit secret.
- A stale `/var/run/docker.pid` stops `dockerd`: remove it when its pid is gone. `/tmp/dockerd.log` says why it failed.
- kind runs here with kubelet `failCgroupV1: false` and containerd `restrict_oom_score_adj = true`; its nodes need a relay to the proxy and its CA.
- PostgreSQL 16 and Redis are installed but stopped (`service postgresql start`).

**Network**
- A blocked host answers `403` with `x-deny-reason: host_not_allowed`. Only the user can change the allowlist; say so in the handoff.
- The proxy decodes `%2F` in paths: keep Cloud Storage object names slash-free, or use the XML path.
- API keys may arrive as proxy-injected headers with a placeholder env var. Do not replace it.
- Where the proxy injects a credential, it replaces your own `Authorization` header: prove an identity by what the service reports.

**GCP** (`$GCP_PROJECT` set; `cloud/gcp/README.md`)
- An attached project is a $0.00 lab unless the repo says otherwise: Always Free services in their free-tier regions. Any cost above zero stops GCP work and goes first in the handoff.
- The `PreToolUse` guard refuses what moves a spend fence or creates a paid resource. Take the refusal as the answer; never route around it.
- Check a permission with `testIamPermissions`, never by trying the action.
- Dry-run a query first and keep `maximum_bytes_billed` on every job. No streaming inserts.

**Tools and turns**
- A foreground Bash call times out at 10 minutes: run long suites and servers with `run_in_background`.
- Run subagents in the foreground, or do not end the turn while one runs.
- Write timestamps from `date -u +%FT%H:%MZ`, never estimated.
- A usage limit can end a session mid-work: push each branch after every commit. The save-work hook pushes unsaved work to `claude/wip/<branch>-<session>`; a resuming session checks `git ls-remote origin 'refs/heads/claude/wip/*'` first.
- The stop hook forces a commit on a dirty tree: `git stash -u` before ending a turn that lands nothing.
- Scheduled wakes overlap and share external quotas.
- A Remote Control session reports back by a comment on a PR this session watches (the `delegating` skill).
- OpenRouter: free models only (ids ending `:free`). A spent free quota means wait or report the gap, never a paid model.
