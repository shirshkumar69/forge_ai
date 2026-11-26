#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv-harbor/bin:$PATH"
exec .venv/bin/python -m forge.qualification "$@"
