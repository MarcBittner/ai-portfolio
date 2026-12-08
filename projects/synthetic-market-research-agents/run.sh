#!/bin/sh
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn mrs.api:app --port "${PORT:-8080}"
