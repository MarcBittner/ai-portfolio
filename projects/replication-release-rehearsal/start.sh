#!/bin/sh
# The demo carries its own PostgreSQL; set DATABASE_URL to use an external server with wal_level=logical instead.
set -e
if [ -z "$DATABASE_URL" ]; then
  # Hosts may mount the image read-only, so the cluster runs from a writable copy.
  rm -rf /tmp/pg && cp -a /home/app/pg /tmp/pg
  # The two limits make a statement that builds a huge text or a huge table fail alone, not the whole server.
  (
    ulimit -f 24576
    ulimit -v 160000
    /usr/lib/postgresql/15/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log -o "-k /tmp -c listen_addresses='' \
      -c wal_level=logical -c shared_buffers=16MB -c max_connections=24 -c max_wal_senders=0 -c max_replication_slots=6 \
      -c max_parallel_workers_per_gather=0 -c jit=off -c work_mem=2MB -c maintenance_work_mem=8MB -c logical_decoding_work_mem=4MB \
      -c temp_file_limit=20MB -c log_min_messages=fatal -c log_checkpoints=off -c max_slot_wal_keep_size=48MB -c fsync=off -c autovacuum=off -c max_wal_size=8MB -c min_wal_size=2MB" start
  )
fi
exec python -m uvicorn rehearsal.main:app --host 0.0.0.0 --port "${PORT:-8080}" --no-access-log
