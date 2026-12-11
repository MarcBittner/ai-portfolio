#!/bin/sh
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn payment_ledger.api:app --port "${PORT:-8080}"
