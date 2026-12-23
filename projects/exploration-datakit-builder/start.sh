#!/bin/sh
set -e
export DATAKIT_DB="${DATAKIT_DB:-/tmp/datakit.sqlite3}"
rm -f "$DATAKIT_DB"
python -m django migrate --no-input -v0
python -m django seed
exec gunicorn datakit.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 8
