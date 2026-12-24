#!/bin/sh
# Both databases are throwaway: a restart starts from empty.
set -e
rm -rf /tmp/db && mkdir -p /tmp/db
redis-server --daemonize yes --bind 127.0.0.1 --save "" --appendonly no --maxmemory 32mb --dir /tmp
mongod --dbpath /tmp/db --bind_ip 127.0.0.1 --port 27017 --wiredTigerCacheSizeGB 0.25 --fork --logpath /tmp/mongod.log --quiet >/dev/null
exec node --max-old-space-size=160 dist/src/main.js
