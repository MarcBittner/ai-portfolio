#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8046}"
case "${1:-help}" in
  serve) PYTHONPATH=src python3 -m uvicorn shardrouter.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  test)  python3 -m pytest -q;;
  lint)  python3 -m ruff check src tests;;
  eval)  PYTHONPATH=src python3 -m shardrouter.evaluate;;
  *) echo "usage: ./run.sh serve|test|lint|eval";;
esac
