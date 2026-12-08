#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8051}"
VENV=".venv"
py() { if [[ -x "$VENV/bin/python" ]]; then "$VENV/bin/python" "$@"; else python3 "$@"; fi; }

case "${1:-help}" in
  setup) python3 -m venv "$VENV" && "$VENV/bin/pip" install -q -e ".[dev]";;
  serve) py -m uvicorn embedded_analytics.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  py -m pytest -q;;
  lint)  py -m ruff check src tests;;
  eval)  py -m embedded_analytics.evaluate --write;;
  ask)   shift; py -m embedded_analytics.cli "$@";;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval|ask";;
esac
