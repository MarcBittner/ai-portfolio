#!/usr/bin/env bash
# Serves on http://localhost:${PORT:-8080}
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn dealready.api:app --port "${PORT:-8080}"
