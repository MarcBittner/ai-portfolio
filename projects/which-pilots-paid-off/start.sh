#!/bin/sh
exec python -m uvicorn paidoff.api:app --host 0.0.0.0 --port "${PORT:-8080}"
