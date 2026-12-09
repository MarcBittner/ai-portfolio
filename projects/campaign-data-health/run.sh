#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' && (cd frontend && npm install && npm run build) ;;
  serve) .venv/bin/gunicorn campaign_health.web:application --bind "127.0.0.1:${PORT:-8040}" --threads 8 ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  eval) .venv/bin/python -m campaign_health.evaluate ;;
  *) echo "usage: run.sh setup|serve|test|eval"; exit 2 ;;
esac
