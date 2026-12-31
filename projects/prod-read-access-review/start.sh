#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/libexec/postgresql17/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=8MB -c max_connections=10 -c max_parallel_workers=0 -c max_worker_processes=2 -c autovacuum=off -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
fi
exec python -m reach
