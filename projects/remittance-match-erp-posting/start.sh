#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  # Data is disposable: a restarted container starts from an empty cluster.
  rm -rf /tmp/pg
  "$PG_BIN/initdb" -D /tmp/pg -U app --auth=trust >/dev/null
  "$PG_BIN/pg_ctl" -D /tmp/pg -l /tmp/pg.log -w -o "-c listen_addresses=127.0.0.1 -k /tmp -c shared_buffers=32MB -c max_connections=20 -c fsync=off" start >/dev/null
  "$PG_BIN/createdb" -h 127.0.0.1 -U app app
fi
if [ -z "$REDIS_URL" ]; then
  redis-server --bind 127.0.0.1 --port 6379 --save '' --appendonly no --daemonize yes >/dev/null
  export REDIS_URL=redis://127.0.0.1:6379/0
fi
DISABLE_DATABASE_ENVIRONMENT_CHECK=1 bin/rails db:schema:load
exec bundle exec puma -C config/puma.rb config.ru
