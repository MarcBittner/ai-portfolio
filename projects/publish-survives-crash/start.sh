#!/bin/sh
# Postgres, the Temporal development server, then the web server. Everything is thrown away on restart.
set -e
pg=/usr/lib/postgresql/15/bin
rm -rf /tmp/pg
$pg/initdb -D /tmp/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
$pg/pg_ctl -D /tmp/pg -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=30 -c jit=off -c fsync=off -c min_wal_size=2MB -c max_wal_size=16MB" -l /tmp/pg.log -w start >/dev/null
rm -f /tmp/temporal.db*
temporal server start-dev --headless --ip 127.0.0.1 --port 7233 --db-filename /tmp/temporal.db --log-level error &
until temporal operator cluster health --address 127.0.0.1:7233 >/dev/null 2>&1; do sleep 1; done
exec node --max-old-space-size=96 dist/server/main.js
