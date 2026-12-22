#!/bin/sh
# Postgres listens on a unix socket in /tmp only and holds sample data, rebuilt on every start.
set -e
BIN=$(echo /usr/lib/postgresql/*/bin)
DATA=/tmp/pg
rm -rf "$DATA" /tmp/.s.PGSQL.5432*
"$BIN/initdb" -D "$DATA" -U app --auth=trust >/dev/null
"$BIN/pg_ctl" -D "$DATA" -w -l /tmp/postgres.log -o "-k /tmp -c listen_addresses= -c shared_buffers=32MB -c max_connections=20 -c timezone=UTC" start >/dev/null
"$BIN/psql" -h /tmp -U app -d postgres -v ON_ERROR_STOP=1 -qc "CREATE DATABASE app"
"$BIN/psql" -h /tmp -U app -d app -v ON_ERROR_STOP=1 -q -1 -f prisma/migrations/0001_init/migration.sql
exec node dist/src/main.js
