#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8074}"
export DJANGO_SETTINGS_MODULE=cycle_desk.settings PYTHONPATH=src
case "${1:-help}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]";;
  serve) .venv/bin/django-admin migrate --run-syncdb -v0 && .venv/bin/django-admin seed_demo && .venv/bin/python -m django runserver "127.0.0.1:$PORT";;
  test)  .venv/bin/python -m pytest -q;;
  lint)  .venv/bin/ruff check src tests;;
  *) echo "usage: ./run.sh setup|serve|test|lint";;
esac
