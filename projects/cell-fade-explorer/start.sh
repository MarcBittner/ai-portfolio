#!/bin/sh
set -e
export DB_PATH="${DB_PATH:-/tmp/cellfade.sqlite3}"
rm -f "$DB_PATH"
django-admin migrate --verbosity 0
django-admin load_sample
exec gunicorn cellfade.wsgi:application --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4 --timeout 60
