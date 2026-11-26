#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv-harbor/bin:$PATH"
case "${1:-}" in
  prepare) shift; exec .venv/bin/python -m forge.production prepare --work workstation "$@";;
  launch) shift; trap 'unset FORGE_API_KEY' EXIT
    if [[ -z "${FORGE_MODEL:-}" ]]; then read -rp 'Provider model ID: ' FORGE_MODEL; export FORGE_MODEL; fi
    if [[ -z "${FORGE_API_KEY:-}" ]]; then read -rsp 'Provider API key (hidden): ' FORGE_API_KEY; printf '\n'; export FORGE_API_KEY; fi
    .venv/bin/python -m forge.production launch --work workstation "$@";;
  *) echo 'Usage: bash scripts/run_production.sh prepare [--tag 8.5.1] | launch --out runs/model-smoke [--target 1]'; exit 2;;
esac
