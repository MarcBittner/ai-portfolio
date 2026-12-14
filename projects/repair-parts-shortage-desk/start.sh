#!/bin/sh
# The database lives in /tmp and is rebuilt on every start; set DATABASE_URL to use an external one.
set -e
if [ -z "$DATABASE_URL" ]; then
  [ -f /tmp/pg/PG_VERSION ] || initdb -D /tmp/pg -U app --auth=trust --wal-segsize=1 --no-sync -E UTF8 >/dev/null
  pg_ctl -D /tmp/pg -l /tmp/pg.log -w start -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c max_wal_size=8MB -c min_wal_size=2MB -c fsync=off" >/dev/null
  createdb -h /tmp -U app parts 2>/dev/null || true
  export DATABASE_URL="postgres://app@localhost/parts?host=/tmp"
fi
exec node dist/src/main.js
