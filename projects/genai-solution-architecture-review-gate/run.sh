#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src ${PYTHON:-python3} -m uvicorn genai_solution_architecture_review_gate.api:app --port "${PORT:-8040}" ;;
  eval)  PYTHONPATH=src ${PYTHON:-python3} -m genai_solution_architecture_review_gate.evaluate --check ;;
  test)  .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
esac
