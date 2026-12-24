#!/bin/sh
# Starts four Node processes, and PostgreSQL unless DATABASE_URL names another one.
set -e
cd "$(dirname "$0")"
export PORT="${PORT:-8080}"
random() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
export INTERNAL_TOKEN="${INTERNAL_TOKEN:-$(random)}" DEMO_SECRET="${DEMO_SECRET:-$(random)}" CONTROL_URL="http://127.0.0.1:$PORT"
if [ -z "$DATABASE_URL" ]; then
  # The image may be mounted read-only, so the cluster runs from a writable copy, new at every start.
  rm -rf /tmp/pg && cp -a "${PG_TEMPLATE:-/var/lib/narrow/pg}" /tmp/pg && rm -f /tmp/pg/postmaster.pid
  pg_ctl -D /tmp/pg -w -l /tmp/postgres.log -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=24MB -c max_connections=40 -c fsync=off -c max_wal_size=64MB -c jit=off -c max_parallel_workers_per_gather=0" start >/dev/null
  export DATABASE_URL="postgres://postgres@127.0.0.1:5432/postgres"
fi
stop() { trap '' TERM INT; kill 0; wait; [ -d /tmp/pg ] && pg_ctl -D /tmp/pg -m fast stop >/dev/null 2>&1; exit 0; }
trap stop TERM INT
# A process that ends is started again; the others go on meanwhile.
keep() { name=$1; shift; while :; do "$@" || true; echo "$name ended, starting it again"; sleep 1; done; }
NODE="node --max-semi-space-size=2"
keep control $NODE --max-old-space-size=112 dist/control.js &
until node -e "fetch('$CONTROL_URL/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"; do sleep 0.3; done
GATEWAY=A keep "gateway A" $NODE --max-old-space-size=72 dist/gateway.js &
GATEWAY=B keep "gateway B" $NODE --max-old-space-size=72 dist/gateway.js &
keep callers $NODE --max-old-space-size=40 dist/callers.js &
wait
