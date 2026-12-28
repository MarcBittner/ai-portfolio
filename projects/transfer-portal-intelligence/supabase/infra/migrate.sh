#!/bin/bash
set -euo pipefail
P=${STACK:-tpi-sb}
ETC=${ETC:-/etc/$P}
eval "$(${SUDO-sudo} cat $ETC/env)"
PSQL="${DOCKER:-sudo -n docker} exec -i -e PGPASSWORD=$POSTGRES_PASSWORD $P-db psql -v ON_ERROR_STOP=1 -q -U supabase_admin -h 127.0.0.1 -d postgres"
$PSQL </dev/null -c "create table if not exists public.tpi_migrations (name text primary key, applied_at timestamptz default now()); revoke all on public.tpi_migrations from anon, authenticated; alter table public.tpi_migrations enable row level security;"
for f in "$MIGRATIONS_DIR"/*.sql; do
  n=$(basename "$f")
  if [ "$($PSQL </dev/null -tA -c "select 1 from public.tpi_migrations where name = '$n'")" = 1 ]; then echo "skip $n"; continue; fi
  { echo "begin;"; cat "$f"; echo "insert into public.tpi_migrations (name) values ('$n'); commit;"; } | $PSQL
  echo "applied $n"
done
$PSQL </dev/null -c "notify pgrst, 'reload schema'"
