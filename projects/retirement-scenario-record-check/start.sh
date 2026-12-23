#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  # A restarted container keeps /tmp, and initdb refuses a used folder.
  rm -rf /tmp/pg /tmp/pgsock
  mkdir -p /tmp/pgsock
  bin=$(ls -d /usr/lib/postgresql/*/bin)
  "$bin/initdb" -D /tmp/pg -U postgres --auth=trust >/dev/null
  "$bin/pg_ctl" -D /tmp/pg -w -o "-c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=20 -k /tmp/pgsock" -l /tmp/pg.log start >/dev/null
  export DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres
fi
export ASPNETCORE_URLS="http://+:${PORT:-8080}"
exec dotnet Planner.Api.dll
