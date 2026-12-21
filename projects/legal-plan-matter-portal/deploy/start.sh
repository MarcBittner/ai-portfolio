#!/bin/sh
# Start one container's worth of the app: local PostgreSQL, the connector microservice, then gunicorn.
set -e

PGBIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -n 1)}"
PGDATA="${PGDATA:-/data/pg}"
PGSOCK="${PG_SOCKET_DIR:-/tmp/pg}"
CONNECTOR_PORT="${CONNECTOR_PORT:-8090}"

mkdir -p "$PGDATA" "$PGSOCK"
if [ ! -f "$PGDATA/PG_VERSION" ]; then
  echo "initdb in $PGDATA"
  "$PGBIN/initdb" -D "$PGDATA" -U demo --auth=trust -E UTF8 --locale=C --wal-segsize=1 >/tmp/initdb.log 2>&1
fi
if ! "$PGBIN/pg_ctl" -D "$PGDATA" status >/dev/null 2>&1; then
  "$PGBIN/pg_ctl" -D "$PGDATA" -w -l /tmp/pg.log -o \
    "-k $PGSOCK -c listen_addresses= -c shared_buffers=16MB -c work_mem=2MB -c max_connections=8 \
     -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c autovacuum=off \
     -c max_parallel_workers_per_gather=0 -c jit=off -c wal_buffers=512kB \
     -c min_wal_size=4MB -c max_wal_size=16MB -c log_min_messages=warning" start
fi
"$PGBIN/createdb" -h "$PGSOCK" -U demo legalplan >/dev/null 2>&1 || true

export DATABASE_URL="postgresql://demo@/legalplan?host=$PGSOCK"
export PYTHONPATH=/app/src
export DJANGO_SETTINGS_MODULE=legalplan.settings
export WEB_DIST=/app/web/dist
export CONNECTOR_URL="http://127.0.0.1:$CONNECTOR_PORT"

python /app/src/manage.py migrate --noinput >/tmp/migrate.log 2>&1
python /app/src/manage.py seed_demo >/tmp/seed.log 2>&1

python /app/services/connector/app.py --host 127.0.0.1 --port "$CONNECTOR_PORT" &
CONNECTOR_PID=$!

gunicorn legalplan.wsgi:application --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 2 --timeout 120 &
GUNICORN_PID=$!

stop_all() {
  kill -TERM "$GUNICORN_PID" 2>/dev/null || true
  kill -TERM "$CONNECTOR_PID" 2>/dev/null || true
  "$PGBIN/pg_ctl" -D "$PGDATA" -m fast stop >/dev/null 2>&1 || true
  wait "$GUNICORN_PID" 2>/dev/null || true
  exit 0
}
trap stop_all TERM INT

wait "$GUNICORN_PID"
