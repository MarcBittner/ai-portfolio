#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8074}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/uvicorn platreview.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  review) .venv/bin/python -m platreview.cli "${2:?plan.json}";;
  *) echo "usage: ./run.sh setup|serve|test|lint|review plan.json";;
esac
