#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) PYTHONPATH=src .venv/bin/uvicorn threat_hunt.api:app --host 127.0.0.1 --port "${PORT:-8040}" --reload;;
  test)  .venv/bin/pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  eval)  PYTHONPATH=src .venv/bin/python -m threat_hunt.evaluate;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
