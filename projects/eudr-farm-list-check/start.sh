#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external PostGIS server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Cleared first so a restarted container starts again.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=32MB -c max_connections=20 -c jit=off -c fsync=off -c min_wal_size=32MB -c max_wal_size=64MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
python -m farmcheck.db
exec gunicorn -b "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4 farmcheck.app:app
