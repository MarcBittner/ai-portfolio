#!/bin/sh
set -e
PGBIN=/usr/lib/postgresql/15/bin
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg
  "$PGBIN/initdb" -D /tmp/pg -U app --auth=trust --no-sync >/dev/null
  "$PGBIN/pg_ctl" -D /tmp/pg -w -o "-k /tmp -h 127.0.0.1 -c shared_buffers=16MB -c max_connections=20 -c fsync=off" -l /tmp/pg.log start >/dev/null
  export DATABASE_URL="Host=127.0.0.1;Username=app;Database=postgres;Maximum Pool Size=8"
fi
ASPNETCORE_URLS="http://+:${PORT}" exec dotnet PumpHistory.Api.dll
