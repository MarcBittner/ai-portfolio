#!/bin/sh
# The demo carries its own PostgreSQL. Set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, and a killed container leaves a lock file, so each start gets a fresh copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=30 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec python -m payonce
