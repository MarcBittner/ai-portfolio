#!/bin/sh
# The demo carries its own PostgreSQL. Set DATABASE_URL to use a server outside instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c synchronous_commit=off -c min_wal_size=2MB -c max_wal_size=8MB -c jit=off" start >/dev/null
  export DATABASE_URL="postgresql://app@localhost/postgres?host=/tmp"
fi
exec node --max-old-space-size=96 dist/server/main.js
