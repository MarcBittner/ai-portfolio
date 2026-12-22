#!/bin/sh
set -e
if [ -z "$DATABASE_URL" ]; then
  BIN=$(echo /usr/lib/postgresql/*/bin)
  rm -rf /tmp/pg
  "$BIN/initdb" -D /tmp/pg -U node -A trust -E UTF8 >/dev/null
  "$BIN/pg_ctl" -D /tmp/pg -w -l /tmp/pg.log -o "-k /tmp -c listen_addresses= -c shared_buffers=16MB -c max_connections=10" start >/dev/null
  export DATABASE_URL="postgresql:///postgres?host=/tmp&user=node"
fi
exec node dist/server.js
