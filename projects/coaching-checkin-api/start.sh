#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg
  initdb -D /tmp/pg -U postgres --auth=trust --no-sync --wal-segsize=1 >/dev/null
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=24MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start >/dev/null
  export DATABASE_URL="postgresql://postgres@/postgres?host=/tmp"
fi
exec /usr/local/bin/coaching-api
