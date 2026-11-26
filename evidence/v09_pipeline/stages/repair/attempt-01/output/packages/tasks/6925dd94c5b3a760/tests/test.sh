#!/bin/bash
set -euo pipefail
exec python /tests/verifier.py --repo /app --tests /tests --out /logs/verifier
