#!/bin/sh
# The demo carries its own PostgreSQL. Set DATABASE_URL to use another server.
set -e
bin=/usr/lib/postgresql/16/bin
if [ -z "$DATABASE_URL" ]; then
  # The image may be read-only, and each start begins with an empty cluster.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  "$bin/pg_ctl" -D /tmp/pg -w -l /tmp/postgres.log \
    -o "-k /tmp -p 5433 -c listen_addresses=127.0.0.1 -c shared_buffers=8MB -c max_connections=12 -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c autovacuum=off -c jit=off -c work_mem=1MB -c temp_file_limit=8MB -c max_parallel_workers=0 -c max_wal_size=64MB -c min_wal_size=32MB" start >/dev/null
fi
java="java -Xmx72m -Xss512k -XX:MaxMetaspaceSize=80m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1"
if [ "$CDS" = write ]; then
  $java -XX:ArchiveClassesAtExit=app.jsa -Dspring.context.exit=onRefresh -jar app.jar
  exec "$bin/pg_ctl" -D /tmp/pg stop >/dev/null
fi
exec $java -XX:SharedArchiveFile=app.jsa -jar app.jar
