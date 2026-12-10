#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) .venv/bin/uvicorn certdesk.api:app --port "${PORT:-8080}" ;;
  test)  .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  eval)  .venv/bin/python -m certdesk.evaluate ;;
  *) echo "usage: ./run.sh setup|serve|test|eval"; exit 1 ;;
esac
