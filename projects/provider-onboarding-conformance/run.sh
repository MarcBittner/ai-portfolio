#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  serve) PYTHONPATH=src exec python3 -m uvicorn provider_onboarding.api:app --host 127.0.0.1 --port "${PORT:-8040}" ;;
  test) exec python3 -m pytest -q ;;
  lint) exec ruff check src tests ;;
  *) echo "usage: ./run.sh serve|test|lint"; exit 1 ;;
esac
