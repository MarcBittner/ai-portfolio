#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q -e ".[dev]"
exec .venv/bin/uvicorn desk.api:app --port "${PORT:-8080}"
