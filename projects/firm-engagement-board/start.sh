#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=30 -c fsync=off" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec python -m firmboard
