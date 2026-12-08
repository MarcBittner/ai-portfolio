#!/usr/bin/env bash
# Applies the migration to a throwaway Postgres and runs the row-level-security probes.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME="bgrls-pg-$$"
docker run -d --rm --name "$NAME" -e POSTGRES_PASSWORD=pg postgres:16-alpine >/dev/null
trap 'docker stop "$NAME" >/dev/null 2>&1 || true' EXIT
for _ in $(seq 1 40); do
  docker exec "$NAME" pg_isready -U postgres >/dev/null 2>&1 && break
  sleep 0.5
done
sleep 1
cat supabase/tests/00_supabase_stub.sql supabase/migrations/0001_foundation.sql \
    supabase/tests/10_seed.sql supabase/tests/20_probes.sql |
  docker exec -i "$NAME" psql -U postgres -v ON_ERROR_STOP=1 -1 -q
