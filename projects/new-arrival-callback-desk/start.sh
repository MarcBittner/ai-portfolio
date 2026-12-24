#!/bin/sh
# The demo carries its own PostgreSQL. Set DATABASE_URL to use another server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # The image may be mounted read-only, so the cluster runs from a fresh writable copy.
  rm -rf /tmp/pg && cp -a /home/node/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://node@localhost/postgres?host=/tmp"
fi
exec node dist/server.cjs
