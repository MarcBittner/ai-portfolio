#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src ${PYTHON:-python3} -m uvicorn pr_security_exception_gate.api:app --port "${PORT:-8041}" ;;
  eval)  PYTHONPATH=src ${PYTHON:-python3} -m pr_security_exception_gate.evaluate --check ;;
  test)  .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
esac
