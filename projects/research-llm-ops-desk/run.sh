#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8057}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]" ;;
  serve) .venv/bin/uvicorn llmops_desk.api:app --host 127.0.0.1 --port "$PORT" ;;
  test)  .venv/bin/python -m pytest -q ;;
  lint)  .venv/bin/ruff check src tests ;;
  *) echo "usage: ./run.sh setup|serve|test|lint" ;;
esac
