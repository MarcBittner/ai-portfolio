#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8031}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/uvicorn resolver.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  eval)  .venv/bin/python -m resolver.evaluate;;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  *) echo "usage: ./run.sh setup|serve|eval|test|lint";;
esac
