#!/bin/sh
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn attackrange.api:app --port "${PORT:-8080}"
