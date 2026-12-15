#!/bin/sh
set -eu
PGDATA=${PGDATA_DIR:-/data/pg}
PGBIN=$(ls -d /usr/lib/postgresql/*/bin | tail -1)
if [ ! -f "$PGDATA/PG_VERSION" ]; then
  mkdir -p "$PGDATA" && chmod 700 "$PGDATA"
  "$PGBIN/initdb" -D "$PGDATA" -A trust -U app -E UTF8 --locale=C.UTF-8 >/dev/null
fi
rm -f "$PGDATA/postmaster.pid"
"$PGBIN/pg_ctl" -D "$PGDATA" -l /tmp/pg.log -w -o "-k /tmp -c listen_addresses='' -c shared_buffers=64MB -c max_connections=30" start >/dev/null
"$PGBIN/psql" -h /tmp -U app -d postgres -tc "SELECT 1 FROM pg_database WHERE datname='nestgen'" | grep -q 1 \
  || "$PGBIN/createdb" -h /tmp -U app nestgen
exec node dist/main.js
