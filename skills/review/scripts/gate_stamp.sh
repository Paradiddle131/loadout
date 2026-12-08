#!/usr/bin/env bash
# Runs a repo's gates on the PR's pushed head and posts the result as the gates record: record.py has the usage.
exec python3 "$(dirname "${BASH_SOURCE[0]}")/record.py" gates "$@"
