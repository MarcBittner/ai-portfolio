#!/bin/sh
# The demo carries its own PostgreSQL and starts from an empty one every time.
# Set DATABASE_URL to use a server of your own, after `npx prisma migrate deploy`.
set -e
if [ -z "$DATABASE_URL" ]; then
  bin=${PG_BIN:-/usr/lib/postgresql/15/bin}
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a "${PG_TEMPLATE:-/home/app/pg}" /tmp/pg
  "$bin/pg_ctl" -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  for f in migrations/*/migration.sql; do
    "$bin/psql" -h /tmp -U app -d postgres -q -v ON_ERROR_STOP=1 -f "$f"
  done
  export DATABASE_URL="postgresql://app@localhost/postgres?host=/tmp"
fi
exec node server.js
