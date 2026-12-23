#!/bin/sh
set -e
export DB_PATH="${DB_PATH:-/tmp/loandesk.sqlite3}"
rm -f "$DB_PATH" "$DB_PATH-journal"
python -m django migrate --noinput
python -m django seed
exec gunicorn loandesk.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4
