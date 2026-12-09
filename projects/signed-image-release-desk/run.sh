#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]" ;;
  serve) .venv/bin/uvicorn release_desk.web:app --port "${PORT:-8040}" ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  eval) .venv/bin/python -m release_desk.evaluate ;;
  *) echo "usage: $0 setup|serve|test|eval"; exit 2 ;;
esac
