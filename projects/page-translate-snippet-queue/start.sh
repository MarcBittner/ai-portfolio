#!/bin/sh
redis-server --save "" --appendonly no --dir /tmp --bind 127.0.0.1 --maxmemory 64mb --daemonize yes >/dev/null
exec node src/server.ts
