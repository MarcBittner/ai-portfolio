#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  BIN=$(ls -d /usr/lib/postgresql/*/bin | head -1)
  rm -rf /tmp/pg
  "$BIN/initdb" -D /tmp/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8 --wal-segsize=1 >/dev/null
  "$BIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-c listen_addresses= -c unix_socket_directories=/tmp -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start >/dev/null
  export PGHOST=/tmp PGUSER=app PGDATABASE=postgres
fi
exec node src/server.ts
