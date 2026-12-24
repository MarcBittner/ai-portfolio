#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  PG=$(ls -d /usr/lib/postgresql/*/bin | tail -1)
  DATA=${PGDATA_DIR:-/tmp/lesson-pg}
  # A throwaway database: a restart begins with an empty folder and the sample data.
  rm -rf "$DATA" && mkdir -p "$DATA/socket" && chmod 700 "$DATA"
  "$PG/initdb" -D "$DATA/data" -U app -E UTF8 --locale=C --auth=trust --no-sync --wal-segsize=1 >/dev/null
  "$PG/pg_ctl" -D "$DATA/data" -w -l "$DATA/log" \
    -o "-k $DATA/socket -c listen_addresses='' -c shared_buffers=24MB -c max_connections=30 -c fsync=off -c autovacuum_naptime=20s -c min_wal_size=2MB -c max_wal_size=16MB" start >/dev/null
  export DATABASE_URL="postgresql://app@/postgres?host=$DATA/socket"
fi
export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=160}"
exec bun dist/supervisor.js
