#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8040}"
VENV=".venv"
py() { if [[ -x "$VENV/bin/python" ]]; then "$VENV/bin/python" "$@"; else python3 "$@"; fi; }

case "${1:-help}" in
  setup) python3 -m venv "$VENV" && "$VENV/bin/pip" install -q -e ".[dev]";;
  serve) py -m uvicorn board_gov.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  py -m pytest -q;;
  lint)  py -m ruff check src tests;;
  eval)  py -m board_gov.evaluate --write;;
  pg)    bash scripts/pg-check.sh;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval|pg";;
esac
