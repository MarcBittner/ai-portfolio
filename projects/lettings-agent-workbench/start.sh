#!/bin/sh
set -e
rm -f "$PGDATA/postmaster.pid" /tmp/.s.PGSQL.5432*
/usr/lib/postgresql/*/bin/pg_ctl -D "$PGDATA" -w -l /tmp/pg.log \
  -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=10 -c fsync=off" start >/dev/null
export DATABASE_URL="${DATABASE_URL:-postgres://node@localhost/postgres?host=/tmp}"
exec node src/server.ts
