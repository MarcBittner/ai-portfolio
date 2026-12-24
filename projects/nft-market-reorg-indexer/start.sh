#!/bin/sh
# The demo carries its own PostgreSQL and Redis; set DATABASE_URL or REDIS_URL to use external ones.
set -e
if [ -z "$REDIS_URL" ]; then
  redis-server --daemonize yes --bind 127.0.0.1 --port 6379 --save '' --appendonly no --maxmemory 16mb --maxmemory-policy allkeys-lru --dir /tmp --logfile /tmp/redis.log
  export REDIS_URL=redis://127.0.0.1:6379
fi
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec node --max-old-space-size=128 dist/server.js
