#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8030}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) PYTHONPATH=src exec "${PY:-python3}" -m uvicorn desktop_sandbox.api:app --host "${HOST:-127.0.0.1}" --port "$PORT";;
  test)  PYTHONPATH=src "${PY:-python3}" -m pytest -q;;
  lint)  ruff check src tests;;
  eval)  PYTHONPATH=src "${PY:-python3}" -m desktop_sandbox.eval;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
