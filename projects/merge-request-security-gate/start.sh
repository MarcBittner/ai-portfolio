#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  PGBIN=$(ls -d /usr/lib/postgresql/*/bin)
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  "$PGBIN/pg_ctl" -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgresql:///postgres?host=/tmp&user=app"
fi
export SECRET_KEY_BASE="${SECRET_KEY_BASE:-$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
bin/rails db:schema:load db:seed
exec bundle exec puma -C config/puma.rb
