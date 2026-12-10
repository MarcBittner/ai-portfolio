#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8047}"
VENV=".venv"
py() { if [[ -x "$VENV/bin/python" ]]; then "$VENV/bin/python" "$@"; else python3 "$@"; fi; }

case "${1:-help}" in
  setup) python3 -m venv "$VENV" && "$VENV/bin/pip" install -q -e ".[dev]";;
  serve) py -m uvicorn alert_desk.api:app --host 127.0.0.1 --port "$PORT";;
  test)  py -m pytest -q;;
  lint)  py -m ruff check src tests;;
  eval)  py -m alert_desk.evaluate;;
  *) echo "usage: ./run.sh setup|serve|test|lint|eval";;
esac
