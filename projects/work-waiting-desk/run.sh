#!/usr/bin/env bash
# ./run.sh serve | test
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { python3 -m venv .venv; .venv/bin/pip install -q -e '.[dev]'; }
case "${1:-serve}" in
  serve) exec .venv/bin/uvicorn wwd.api:app --app-dir src --port "${PORT:-8080}" ;;
  test)  exec .venv/bin/pytest -q ;;
  *) echo "usage: ./run.sh serve|test" >&2; exit 2 ;;
esac
