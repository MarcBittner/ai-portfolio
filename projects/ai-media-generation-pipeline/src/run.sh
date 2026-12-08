#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
VENV=.venv
PORT="${PORT:-8012}"
case "${1:-help}" in
  setup) python3 -m venv "$VENV" && "$VENV/bin/pip" install -q -e ".[dev]" ;;
  serve) PYTHONPATH=src "$VENV/bin/uvicorn" mediagen.api:app --host 127.0.0.1 --port "$PORT" ;;
  test)  "$VENV/bin/python" -m pytest -q ;;
  lint)  "$VENV/bin/ruff" check src tests ;;
  eval)  PYTHONPATH=src "$VENV/bin/python" -m mediagen.evals --write ;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval" ;;
esac
