#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=32MB -c max_wal_size=64MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
if [ $# -gt 0 ]; then exec "$@"; fi
exec python -m soapdesk
