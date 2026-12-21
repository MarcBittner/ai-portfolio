#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8093}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]" ;;
  serve) PYTHONPATH=src .venv/bin/uvicorn cltrace.api:app --host 127.0.0.1 --port "$PORT" --reload ;;
  test)  .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  lint)  .venv/bin/ruff check src tests ;;
  *) echo "usage: ./run.sh setup|serve|test|lint" ;;
esac
