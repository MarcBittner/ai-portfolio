#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server with PostGIS instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/desk/pg /tmp/pg
  /usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c jit=off -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgres://desk@localhost/postgres?host=/tmp"
fi
export ASPNETCORE_HTTP_PORTS="$PORT"
exec dotnet HindsightCheck.dll
