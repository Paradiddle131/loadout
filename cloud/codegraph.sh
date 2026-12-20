#!/usr/bin/env bash
# Runs spannercg in its local mode only: a Spanner backend named by the environment or a machine config
# would make index and sync publish to it and the MCP server read from it, so neither reaches spannercg.
unset "${!SPANNERCG_SPANNER_@}" "${!SPANNERCG_REGISTRY_@}"
XDG_CONFIG_HOME=/nonexistent exec spannercg "$@"
