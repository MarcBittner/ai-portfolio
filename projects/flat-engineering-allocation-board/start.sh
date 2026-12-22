#!/bin/sh
set -e
rm -f "${BOARD_DB:=/tmp/board.sqlite3}"
export BOARD_DB
django-admin migrate --verbosity 0
exec gunicorn board.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4 --timeout 60
