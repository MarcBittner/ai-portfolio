#!/bin/sh
set -eu
# Without DATABASE_URL the container runs its own throwaway Postgres on a unix socket.
if [ -z "${DATABASE_URL:-}" ]; then
  BIN=$(ls -d /usr/lib/postgresql/*/bin | head -1)
  rm -rf /tmp/pg
  "$BIN/initdb" -D /tmp/pg -U app --auth=trust -E UTF8 --no-sync >/dev/null
  "$BIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-k /tmp -c listen_addresses= -c shared_buffers=16MB -c max_connections=20 -c fsync=off" start >/dev/null
  "$BIN/createdb" -h /tmp -U app adjudication
  export DATABASE_URL="postgresql://app@%2Ftmp/adjudication"
fi
exec gunicorn platform_core.wsgi:application --bind "0.0.0.0:${PORT}" --workers 1 --threads 4
