#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8088}"
PY="${PY:-.venv/bin/python}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) PYTHONPATH=src exec "$PY" -m uvicorn mfad.api:app --host 127.0.0.1 --port "$PORT";;
  test)  "$PY" -m pytest -q;;
  lint)  "$PY" -m ruff check src tests;;
  eval)  PYTHONPATH=src "$PY" -m mfad.evaluate;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
