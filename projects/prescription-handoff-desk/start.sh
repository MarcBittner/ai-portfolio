#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # A restarted container still has the old copy, so clear it first.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=24MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=16MB" start
  export DATABASE_URL="postgresql://app@localhost/postgres?host=/tmp"
fi
export APP_KEY="${APP_KEY:-base64:$(head -c 32 /dev/urandom | base64)}"
php artisan demo:seed
(while sleep 60; do php artisan deliveries:retry >/dev/null || true; done) &
export PHP_CLI_SERVER_WORKERS=3
cd public
exec php -d display_errors=0 -S "0.0.0.0:${PORT:-8080}" index.php
