#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src ${PYTHON:-python3} -m uvicorn ai_assisted_code_change_bar.api:app --port "${PORT:-8040}" ;;
  eval)  PYTHONPATH=src ${PYTHON:-python3} -m ai_assisted_code_change_bar.evaluate --check ;;
  test)  .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
esac
