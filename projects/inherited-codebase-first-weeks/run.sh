#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8062}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/uvicorn firstweeks.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  eval)  PYTHONPATH=src .venv/bin/python -m firstweeks.evalrun;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
