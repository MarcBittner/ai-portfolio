#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src .venv/bin/uvicorn partner_api.api:app --port "${PORT:-8080}" ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  *) echo "usage: ./run.sh setup|serve|test"; exit 1 ;;
esac
