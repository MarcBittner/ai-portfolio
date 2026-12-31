#!/bin/sh
# Postgres, the Temporal development server, then the web server. Everything is thrown away on restart,
# and the container ends (so that it is started again) as soon as one of the three is gone.
set -e
pg=/usr/lib/postgresql/15/bin
rm -rf /tmp/pg
$pg/initdb -D /tmp/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
$pg/pg_ctl -D /tmp/pg -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=30 -c jit=off -c fsync=off -c min_wal_size=2MB -c max_wal_size=16MB" -l /tmp/pg.log -w start >/dev/null
rm -f /tmp/temporal.db*
GOMEMLIMIT=160MiB temporal server start-dev --headless --ip 127.0.0.1 --port 7233 --db-filename /tmp/temporal.db --log-level error &
temporal_pid=$!
until temporal operator cluster health --address 127.0.0.1:7233 >/dev/null 2>&1; do sleep 1; done
node --max-old-space-size=96 dist/server/main.js &
web_pid=$!
trap 'exit 0' TERM INT
while kill -0 $temporal_pid 2>/dev/null && kill -0 $web_pid 2>/dev/null && $pg/pg_ctl -D /tmp/pg status >/dev/null; do sleep 2 & wait $!; done
echo "a part of the demo is gone, ending" >&2
exit 1
