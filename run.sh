#!/usr/bin/env bash
# Run ReceiptLens on one or more receipt images.
#   ./run.sh eval/images/r01_clean.png
#   ./run.sh --eval            # full evaluation set -> RESULTS.md and results/results.json
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
if [ "${1:-}" = "--eval" ]; then
  shift
  exec "$PY" eval/evaluate.py "$@"
fi
if [ $# -eq 0 ]; then
  set -- eval/images/r01_clean.png
fi
exec "$PY" receiptlens.py "$@"
