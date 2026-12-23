#!/bin/sh
set -e
# The registry stores absolute paths, so the seed is copied back to the path it was built at.
rm -rf /app/state
cp -r /app/seed /app/state
exec uvicorn --factory promodesk.app:create_app --host 0.0.0.0 --port "${PORT:-8080}"
