# GCP projects in cloud sessions: the $0 kit

A cloud environment that sets `GCP_PROJECT` gives its sessions a real GCP project.
These layers keep the project at $0.00 without relying on the agent to remember.

| Layer | Where | What it stops |
|---|---|---|
| IAM: narrow credential | the project (owner, once) | spend-raising changes: APIs, IAM, quotas, paid products |
| Quotas | the project (owner, once) | BigQuery query bytes per day |
| Guard hook | [`guard.py`](guard.py), a `PreToolUse` hook on Bash | risky commands, before they run |
| Tool defaults | `status.sh` writes `~/.bigqueryrc` | any `bq query` above the byte cap |
| Session context | [`status.sh`](status.sh), run by the session-start hook | blind sessions: month-to-date cost and cap at each start |
| The rule | [`cloud/CLAUDE.md`](../CLAUDE.md) | what the hooks cannot see |
| Kill switch (optional) | the repo's infrastructure | a runaway the other layers miss |

## The narrow credential

The proxy's credential is a service account. Give it no role that can move a fence.
The owner keeps the powers that raise spend.

A starting set for a BigQuery lab, granted on the project:

- `roles/viewer`
- `roles/bigquery.jobUser` and `roles/bigquery.dataEditor`
- `roles/serviceusage.serviceUsageConsumer`

Add a product's role only when the work reaches it.
Never grant owner, editor, service usage admin, project IAM admin, key admin, or any quota or billing role.

`status.sh` checks the fences with `testIamPermissions` each session.
Never test a fence by trying what it forbids.

Turn off unused APIs. Disable the `cloudapis.googleapis.com` bundle first, then the BigQuery reservation API.

## The guard

`guard.py` reads each Bash command before it runs. It refuses:

- enabling APIs, and IAM, quota, billing or budget changes;
- service account keys;
- paid-only products, and buckets outside free regions;
- BigQuery reservations, commitments and streaming inserts;
- `bq query` above the cap;
- the same writes sent with `curl` to `*.googleapis.com`.

It cannot see code that calls Google's client libraries. IAM is the fence there.
The cap is `$GCP_MAX_BYTES_BILLED`, default 1 GiB per query.
Tests: `uvx --from pytest==8.4.2 pytest -q cloud/gcp/tests`.

## The kill switch

Budgets alert. They do not stop spend.
Google's stop is a budget that publishes to Pub/Sub, and a program that unlinks billing from the project.
That shuts down every resource, so set the threshold well above the first cent.
Build it from Eventarc and Cloud Workflows, which stay at $0.00. A Cloud Run function's image costs money.
Notifications lag the spend by hours. The switch limits a runaway; it cannot prevent one.
The owner applies it from the repo's infrastructure, since it needs IAM this credential lacks.
