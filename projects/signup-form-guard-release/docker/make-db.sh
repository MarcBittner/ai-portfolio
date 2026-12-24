#!/bin/sh
set -e
initdb -D /app/pg-made -U postgres --auth=trust --no-sync -E UTF8 --locale=C >/dev/null
cat >> /app/pg-made/postgresql.conf <<'C'
listen_addresses = '127.0.0.1'
unix_socket_directories = '/tmp'
max_connections = 20
shared_buffers = 24MB
work_mem = 4MB
jit = off
max_worker_processes = 2
max_parallel_workers_per_gather = 0
wal_level = minimal
max_wal_senders = 0
# Nothing here outlives the container.
fsync = off
synchronous_commit = off
full_page_writes = off
max_wal_size = 64MB
min_wal_size = 32MB
C
pg_ctl -D /app/pg-made -s -w -o '-c wal_level=minimal' start
createdb -h 127.0.0.1 -U postgres app
php artisan migrate --force
php artisan sample:store
vacuumdb -h 127.0.0.1 -U postgres -q --analyze app
pg_ctl -D /app/pg-made -s -m fast stop
