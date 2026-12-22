#!/bin/sh
set -e
export PGDATA=/tmp/pgdata
rm -rf "$PGDATA"
mkdir -p "$PGDATA"
initdb -D "$PGDATA" -A trust --no-sync >/dev/null
pg_ctl -D "$PGDATA" -w -l /tmp/pg.log \
  -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c synchronous_commit=off -c work_mem=2MB -c maintenance_work_mem=8MB -c wal_buffers=1MB -c max_wal_size=64MB" start >/dev/null
exec node --max-old-space-size=96 dist/src/server.js
