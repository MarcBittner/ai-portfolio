#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8031}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) PYTHONPATH=src exec "${PY:-.venv/bin/python}" -m uvicorn gateway_appsec.api:app --host 127.0.0.1 --port "$PORT";;
  test)  "${PY:-.venv/bin/python}" -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  eval)  PYTHONPATH=src "${PY:-.venv/bin/python}" -m gateway_appsec.evaluate;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
