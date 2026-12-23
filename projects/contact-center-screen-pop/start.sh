#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  /usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=20 -c max_parallel_workers_per_gather=0 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgres://app@127.0.0.1:5432/postgres"
fi
exec java -Xmx80m -Xss256k -XX:MaxMetaspaceSize=80m -XX:ReservedCodeCacheSize=24m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port="${PORT:-8080}" -jar /app/app.jar
