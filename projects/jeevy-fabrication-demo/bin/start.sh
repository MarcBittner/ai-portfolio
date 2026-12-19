#!/bin/sh
set -eu
PGBIN=$(ls -d /usr/lib/postgresql/*/bin | tail -1)
if [ -n "${DATA_DIR:-}" ] && [ -w "$DATA_DIR" ]; then PGDATA="$DATA_DIR/pg"; else PGDATA=/tmp/pg; fi
rm -rf "$PGDATA"
mkdir -p "$PGDATA"
chmod 700 "$PGDATA"
"$PGBIN/initdb" -D "$PGDATA" -A trust -U app -E UTF8 --locale=C.UTF-8 --wal-segsize=1 >/dev/null
"$PGBIN/pg_ctl" -D "$PGDATA" -l /tmp/pg.log -w \
  -o "-k /tmp -c listen_addresses='' -c fsync=off -c synchronous_commit=off -c shared_buffers=64MB -c max_connections=40 -c min_wal_size=32MB -c max_wal_size=96MB -c max_parallel_workers_per_gather=2" start >/dev/null
"$PGBIN/createdb" -h /tmp -U app shopline
export DATABASE_URL="postgresql://app@/shopline?host=/tmp"
export SIM_BASE_URL="http://127.0.0.1:${PORT:-8080}"
exec uvicorn shopline.api:app --host 0.0.0.0 --port "${PORT:-8080}"
