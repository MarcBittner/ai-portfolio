#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
case "$1" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src .venv/bin/uvicorn strangler.api:app --port 8071 ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  *) echo "usage: run.sh setup|serve|test"; exit 1 ;;
esac
