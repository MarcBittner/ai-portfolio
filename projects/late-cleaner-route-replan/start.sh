#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg /tmp/.s.PGSQL* && cp -a /home/app/pg /tmp/pg && rm -f /tmp/pg/postmaster.pid
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@/postgres" PGHOST=/tmp
else
  python -m django migrate
fi
exec python -m gunicorn nightdesk.wsgi --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 8 --timeout 60 --worker-tmp-dir /tmp --no-control-socket
