#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c max_wal_size=32MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
else
  python -m pricefile migrate --noinput
fi
exec gunicorn pricefile.wsgi:application --bind "0.0.0.0:${PORT:-8080}" --worker-tmp /tmp --workers 1 --threads 6 --timeout 60 --preload --no-control-socket
