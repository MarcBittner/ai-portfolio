#!/bin/sh
# The container carries its own throwaway Redis; set REDIS_URL to use another one.
set -e
rm -rf /tmp/match
mkdir -p /tmp/match
export TMPDIR=/tmp/match
if [ -z "$REDIS_URL" ]; then
  redis-server --port 0 --unixsocket /tmp/match/redis.sock --save '' --appendonly no \
    --maxmemory 32mb --dir /tmp/match --daemonize yes --logfile /tmp/match/redis.log
  i=0
  while [ ! -S /tmp/match/redis.sock ] && [ "$i" -lt 100 ]; do sleep 0.05; i=$((i + 1)); done
  export REDIS_URL=unix:///tmp/match/redis.sock
fi
exec /app/app
