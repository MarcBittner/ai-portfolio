#!/bin/sh
set -e
rm -f "$PGDATA/postmaster.pid"
"$PGBIN/pg_ctl" -D "$PGDATA" -w -l /tmp/postgres.log -o "-c listen_addresses=127.0.0.1 -k /tmp \
  -c shared_buffers=24MB -c max_connections=20 -c fsync=off -c full_page_writes=off" start
redis-server --daemonize yes --bind 127.0.0.1 --save "" --maxmemory 16mb --dir /tmp
python manage.py worker &
exec gunicorn sot.wsgi:application --bind "0.0.0.0:${PORT}" --workers 1 --threads 4 --timeout 60
