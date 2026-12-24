#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
PYTHONPATH=src exec uvicorn desktop_release.api:app --port "${PORT:-8080}"
