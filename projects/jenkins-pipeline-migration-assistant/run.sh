#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  setup) python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' ;;
  serve) PYTHONPATH=src exec .venv/bin/uvicorn jenkins_migration.api:app --port "${PORT:-8031}" ;;
  eval) PYTHONPATH=src .venv/bin/python -c "import json;from jenkins_migration import evaluate;r=evaluate.run();print(json.dumps(r['summary']));raise SystemExit(0 if r['passed'] else 1)" ;;
  test) .venv/bin/ruff check src tests && .venv/bin/pytest -q ;;
esac
