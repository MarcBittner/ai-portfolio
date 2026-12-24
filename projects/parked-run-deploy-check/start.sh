#!/bin/sh
# The demo carries its own PostgreSQL. Set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  d="${TMPDIR:-/tmp}/parked-pg"
  rm -rf "$d"
  initdb -D "$d" -U app --auth=trust --no-sync --wal-segsize=1 -E UTF8 --locale=C >/dev/null
  pg_ctl -D "$d" -l "$d.log" -w start -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c jit=off -c min_wal_size=2MB -c max_wal_size=8MB" >/dev/null
  export DATABASE_URL="postgres://app@localhost/postgres?host=/tmp"
fi
exec node dist/src/main.js
