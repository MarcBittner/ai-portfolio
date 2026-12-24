#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=24MB -c max_connections=30 -c fsync=off -c max_wal_size=64MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
  export SEEDED=1
fi
[ -n "$SEEDED" ] || python -m caregap
exec gunicorn caregap.wsgi:application --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 4 --timeout 120
