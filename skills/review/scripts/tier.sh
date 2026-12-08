#!/usr/bin/env bash
# Prints the review tier of a change's paths, then the paths that decided it: tiers.py has the rules.
exec python3 "$(dirname "${BASH_SOURCE[0]}")/tiers.py" "$@"
