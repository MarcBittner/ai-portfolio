#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  # A killed container leaves this behind, and the reused process ids can make PostgreSQL believe it.
  rm -f "$PGDATA/postmaster.pid"
  pg_ctl -w -t 120 -l /tmp/postgres.log -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=64MB -c max_connections=20 -c fsync=off" start
  export DATABASE_URL="postgres://postgres:@127.0.0.1:5432/postgres"
fi
exec java -Xmx128m -Xss512k -XX:MaxMetaspaceSize=64m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -cp "/app/lib/*" triage.AppKt
