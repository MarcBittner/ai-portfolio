#!/usr/bin/env bash
# Usage: ./run.sh setup|serve|test|lint|eval|ui
set -euo pipefail
cd "$(dirname "$0")"
VENV=.venv
case "${1:-help}" in
  setup) python3 -m venv $VENV && $VENV/bin/pip install -q -e ".[dev]" && echo "ok: ./run.sh ui then ./run.sh serve";;
  ui)    (cd ui && npm ci --no-audit --no-fund && npx tsc --noEmit && npm run build);;
  serve) $VENV/bin/uvicorn gpu_console.api:app --host 127.0.0.1 --port "${PORT:-8030}";;
  test)  $VENV/bin/python -m pytest -q;;
  lint)  $VENV/bin/ruff check src tests;;
  eval)  $VENV/bin/python -m gpu_console.evaluate "${@:2}";;
  *) sed -n 2p "$0";;
esac
