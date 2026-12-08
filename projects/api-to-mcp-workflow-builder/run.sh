#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8040}"
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/uvicorn mcp_workflow_builder.api:app --host 127.0.0.1 --port "$PORT" --reload;;
  mcp)   .venv/bin/python -m mcp_workflow_builder.server;;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  eval)  .venv/bin/python -m mcp_workflow_builder.evaluate;;
  *) echo "usage: ./run.sh setup|serve|mcp|test|lint|eval";;
esac
