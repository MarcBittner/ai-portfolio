#!/bin/sh
# Carries its own PostgreSQL unless DATABASE_URL points at an external server.
set -e
if [ -z "$DATABASE_URL" ]; then
  BIN=$(ls -d /usr/lib/postgresql/*/bin)
  rm -rf /tmp/pg
  "$BIN/initdb" -D /tmp/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8 --wal-segsize=1 >/dev/null
  "$BIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-c listen_addresses= -c unix_socket_directories=/tmp -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start >/dev/null
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec node src/server.ts
