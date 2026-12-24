#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use another server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # The image may be mounted read-only and a stopped demo leaves files behind, so each start
  # works on a clean copy of the empty cluster made at build time.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c jit=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@localhost/postgres?host=/tmp"
fi
exec node --max-old-space-size=96 src/server/main.ts
