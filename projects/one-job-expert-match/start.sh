#!/bin/sh
set -e
exec python -m uvicorn onejob.app:app --host 0.0.0.0 --port "${PORT:-8080}"
