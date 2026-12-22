#!/bin/sh
set -e
BIN=$(ls -d /usr/lib/postgresql/*/bin)
export PGDATA=/tmp/pgdata
rm -rf "$PGDATA"
"$BIN/initdb" -D "$PGDATA" -U app --auth=trust -E UTF8 --locale=C.UTF-8 --wal-segsize=1 >/dev/null
"$BIN/pg_ctl" -D "$PGDATA" -w -l /tmp/pg.log -o "-c listen_addresses= -c unix_socket_directories=/tmp -c shared_buffers=16MB -c max_connections=20 -c work_mem=2MB -c maintenance_work_mem=8MB -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c min_wal_size=8MB -c max_wal_size=24MB" start >/dev/null
export PGHOST=/tmp PGUSER=app PGDATABASE=postgres
exec node src/server.ts
