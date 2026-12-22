#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
  serve) .venv/bin/uvicorn form_platform_vuln_fix_desk.api:app --port "${PORT:-8080}" ;;
  *) echo "usage: ./run.sh setup|test|serve" >&2; exit 2 ;;
esac
