#!/bin/sh
set -e
BIN=$(ls -d /usr/lib/postgresql/*/bin)
PGDATA=${DATA_DIR:-/tmp}/pg
rm -f "$PGDATA/postmaster.pid"
[ -s "$PGDATA/PG_VERSION" ] || "$BIN/initdb" -D "$PGDATA" -A trust -U app >/dev/null
"$BIN/pg_ctl" -D "$PGDATA" -w -l /tmp/pg.log \
  -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c shared_buffers=24MB -c max_connections=20 -c fsync=off -c synchronous_commit=off" start
"$BIN/createdb" -h 127.0.0.1 -U app lreb 2>/dev/null || true
export DATABASE_URL=postgresql://app@127.0.0.1/lreb
exec uvicorn lreb.api:app --host 0.0.0.0 --port "${PORT}"
