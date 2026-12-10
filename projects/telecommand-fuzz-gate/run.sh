#!/bin/sh
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn tcfuzz.api:app --port "${PORT:-8080}"
