#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8020}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]" ;;
  serve) .venv/bin/uvicorn dataroom.api:app --host 127.0.0.1 --port "$PORT" --reload ;;
  test)  .venv/bin/python -m pytest -q ;;
  lint)  .venv/bin/ruff check src tests ;;
  eval)  PYTHONPATH=src python3 -m dataroom.evalrun "${@:2}" ;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval [--variant full|no_dedupe|no_paren_negative|survivors_nrr|no_entity_norm]" ;;
esac
