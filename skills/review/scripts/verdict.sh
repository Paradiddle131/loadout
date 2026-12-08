#!/usr/bin/env bash
# Checks the verifier's output against the round's plan and posts it as the review record: record.py has the usage.
exec python3 "$(dirname "${BASH_SOURCE[0]}")/record.py" verdict "$@"
