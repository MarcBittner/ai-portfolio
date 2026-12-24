#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to a superuser of another server to use that instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # A restarted container keeps /tmp, and initdb refuses a used folder.
  rm -rf /tmp/pg /tmp/pgsock
  mkdir -p /tmp/pgsock
  bin=/usr/lib/postgresql/17/bin
  "$bin/initdb" -D /tmp/pg -U postgres --auth=trust --no-sync --wal-segsize=1 >/dev/null
  # The limits stop a visitor's statement from taking the machine's memory (KB) or disk (512-byte blocks, per file).
  (
    ulimit -v 200000
    ulimit -f 200000
    "$bin/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log \
      -o "-k /tmp/pgsock -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c work_mem=2MB -c maintenance_work_mem=16MB -c max_connections=20 -c max_parallel_workers_per_gather=0 -c max_parallel_maintenance_workers=0 -c jit=off -c autovacuum=off -c fsync=off -c min_wal_size=2MB -c max_wal_size=32MB" \
      start >/dev/null
  )
  export DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres
fi
export ASPNETCORE_URLS="http://+:${PORT:-8080}"
exec dotnet Rehearsal.Api.dll
