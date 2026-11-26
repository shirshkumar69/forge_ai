#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -c 'import sys; assert sys.version_info >= (3,12), "Python 3.12 or newer required"'
command -v git >/dev/null
command -v docker >/dev/null
docker info --format '{{.ServerVersion}}' >/dev/null
python3 -m venv .venv
python3 -m venv .venv-harbor
.venv/bin/python -m pip install pytest==9.0.2
.venv-harbor/bin/python -m pip install harbor==0.25.0
export PATH="$PWD/.venv-harbor/bin:$PATH"
.venv/bin/python -m pytest -q tests
.venv/bin/python -m forge.production doctor --out workstation/doctor
