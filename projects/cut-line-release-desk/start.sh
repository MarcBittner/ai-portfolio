#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql://app@localhost/postgres?host=/tmp"
fi
php /app/src/seed-cli.php
export PHP_CLI_SERVER_WORKERS=4
exec php -d display_errors=0 -S "0.0.0.0:${PORT}" -t /app/public /app/public/index.php
