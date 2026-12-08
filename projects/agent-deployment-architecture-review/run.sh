#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8031}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/uvicorn agent_arch_review.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  eval)  .venv/bin/python -m agent_arch_review.evaluate;;
  demo)  .venv/bin/python -m agent_arch_review.demo;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval|demo";;
esac
