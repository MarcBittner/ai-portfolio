#!/usr/bin/env sh
# ./run.sh serve | test | lint   (needs PostgreSQL server binaries: apt install postgresql, or PG_BIN=<dir>)
cd "$(dirname "$0")" || exit 1
case "$1" in
  serve) PYTHONPATH=src exec python -m uvicorn intake_desk.api:app --port "${PORT:-8160}" ;;
  test) exec python -m pytest -q ;;
  lint) exec ruff check src tests ;;
  *) echo "usage: run.sh serve|test|lint"; exit 2 ;;
esac
