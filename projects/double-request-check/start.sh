#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server (a superuser) instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  data=${TMPDIR:-/tmp}/pg
  rm -rf "$data"
  initdb -D "$data" -U postgres --auth=trust --no-sync --wal-segsize=1 >/dev/null
  # The databases are thrown away at each start, so nothing here needs to survive a crash.
  pg_ctl -D "$data" -w -l "${TMPDIR:-/tmp}/postgres.log" \
    -o "-k '' -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=30 -c fsync=off -c full_page_writes=off -c min_wal_size=2MB -c max_wal_size=16MB -c autovacuum_max_workers=1 -c max_parallel_workers=0 -c max_worker_processes=2" start >/dev/null
  export DATABASE_URL="postgresql://postgres@127.0.0.1:5432/postgres"
fi
exec node --max-old-space-size=112 dist/server/main.js
