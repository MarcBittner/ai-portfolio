#!/bin/sh
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn pack_wallet.api:app --port "${PORT:-8080}"
