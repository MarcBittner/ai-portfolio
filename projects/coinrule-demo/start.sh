#!/bin/sh
set -e
DATA="${DATA_DIR:-/tmp}/mongo"
rm -rf "$DATA"
mkdir -p "$DATA"
mongod --dbpath "$DATA" --bind_ip 127.0.0.1 --port 27017 --wiredTigerCacheSizeGB 0.25 --nounixsocket --fork --logpath /tmp/mongod.log --quiet
exec node /app/dist/server/index.cjs
