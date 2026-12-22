#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  BIN=$(echo /usr/lib/postgresql/*/bin)
  rm -rf /tmp/pg
  "$BIN/initdb" -D /tmp/pg -U app --auth=trust --no-sync >/dev/null
  "$BIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-k /tmp -c listen_addresses= -c shared_buffers=16MB -c max_connections=20 -c fsync=off" start >/dev/null
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec uvicorn interface_desk.app:app --host 0.0.0.0 --port "${PORT:-8080}"
