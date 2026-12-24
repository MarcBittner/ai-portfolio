#!/bin/bash
# The demo carries its own PostgreSQL. Set DATABASE_URL to use another one, with the migrations applied.
set -e
cd "$(dirname "$0")"
if [ -z "$DATABASE_URL" ]; then
  # A throwaway database: every start begins with a fresh copy of the migrated one.
  rm -rf /tmp/pg && cp -a /srv/pg /tmp/pg && chmod 700 /tmp/pg
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=40 -c jit=off -c fsync=off -c max_wal_size=64MB -c autovacuum_max_workers=1" start
  export DATABASE_URL="postgresql://postgres@localhost/app?host=/tmp"
fi
export NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
node --max-old-space-size=128 apps/api/dist/main.js &
HOSTNAME=0.0.0.0 PORT="${PORT:-8080}" node --max-old-space-size=80 apps/web/.next/standalone/apps/web/server.js &
trap 'kill $(jobs -p) 2>/dev/null' TERM INT
# When one of the two ends, the container ends, and its host starts it again.
wait -n
kill $(jobs -p) 2>/dev/null
exit 1
