#!/bin/sh
# Postgres listens on a unix socket in /tmp only; the data directory is disposable sample data.
set -e
BIN=$(echo /usr/lib/postgresql/*/bin)
DATA=/data/pg
[ -f "$DATA/PG_VERSION" ] || "$BIN/initdb" -D "$DATA" -U app --auth=trust >/dev/null
"$BIN/pg_ctl" -D "$DATA" -w -l /tmp/postgres.log -o "-k /tmp -c listen_addresses= -c shared_buffers=32MB -c max_connections=20 -c timezone=UTC" start >/dev/null
psql() { "$BIN/psql" -h /tmp -U app -v ON_ERROR_STOP=1 -tAq "$@"; }
[ "$(psql -d postgres -c "SELECT 1 FROM pg_database WHERE datname='app'")" = 1 ] || psql -d postgres -c "CREATE DATABASE app"
[ -n "$(psql -d app -c "SELECT to_regclass('\"Check\"')")" ] || psql -d app -1 -f prisma/migrations/0001_init/migration.sql
exec node dist/server.js
