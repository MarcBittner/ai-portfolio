#!/usr/bin/env sh
# ./run.sh serve | test   (needs PostgreSQL server binaries: apt install postgresql, or PG_BIN=<dir>)
cd "$(dirname "$0")" || exit 1
case "$1" in
  serve) PYTHONPATH=src exec python -m uvicorn practice_desk.api:app --port "${PORT:-8150}" ;;
  test) exec python -m pytest -q ;;
  *) echo "usage: run.sh serve|test"; exit 2 ;;
esac
