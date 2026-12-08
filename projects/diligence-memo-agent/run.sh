#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8010}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]" ;;
  serve) .venv/bin/uvicorn dmemo.api:app --host 127.0.0.1 --port "$PORT" --reload ;;
  test)  .venv/bin/python -m pytest -q ;;
  lint)  .venv/bin/ruff check src tests ;;
  eval)  PYTHONPATH=src python3 -m dmemo.evalrun "${@:2}" ;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval [--variant full|no_ocr_repair|no_unreadable_check]" ;;
esac
