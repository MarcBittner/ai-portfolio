#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  "$PG_BIN/pg_ctl" -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -h 127.0.0.1 -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  export DATABASE_URL="postgres://app@127.0.0.1:5432/postgres"
fi
exec java -Xms32m -Xmx96m -Xss512k -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:ReservedCodeCacheSize=32m -XX:MaxMetaspaceSize=96m -jar /app/app.jar
