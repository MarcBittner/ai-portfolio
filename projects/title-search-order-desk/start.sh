#!/bin/sh
set -e
PGBIN=$(ls -d /usr/lib/postgresql/*/bin)
rm -rf /tmp/pg
"$PGBIN/initdb" -D /tmp/pg -U postgres -A trust >/dev/null
"$PGBIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=20 -c max_wal_size=80MB -c min_wal_size=32MB" start >/dev/null
temporal server start-dev --headless --ip 127.0.0.1 --log-level error >/tmp/temporal.log 2>&1 &
exec node --max-old-space-size=160 src/server.ts
