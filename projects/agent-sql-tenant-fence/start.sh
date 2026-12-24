#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  dir="${TMPDIR:-/tmp}/pg"
  rm -rf "$dir" && cp -a /opt/pg "$dir"
  /opt/pgbin/pg_ctl -D "$dir" -w -l "$dir/server.log" \
    -o "-k /tmp -c listen_addresses='' -c shared_buffers=16MB -c max_connections=20 -c fsync=off -c min_wal_size=2MB -c max_wal_size=8MB" start
  # Each connection may grow by 24 MB. A greedy query then gets an error instead of taking the container down.
  pid=$(head -1 "$dir/postmaster.pid")
  size=$(awk '/^VmSize/ {print $2}' "/proc/$pid/status")
  prlimit --pid "$pid" --as=$(((size + 24576) * 1024)) || echo "no memory cap on PostgreSQL"
  export DATABASE_URL="postgresql://app@/postgres?host=/tmp"
fi
exec node --max-old-space-size=96 src/main.ts
