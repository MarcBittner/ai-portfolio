#!/usr/bin/env bash
# The database is throwaway: it is emptied on every start, so a restart cannot trip on old files.
rm -rf /tmp/mongo && mkdir -p /tmp/mongo
mongod --dbpath /tmp/mongo --bind_ip 127.0.0.1 --nounixsocket --wiredTigerCacheSizeGB 0.25 --setParameter diagnosticDataCollectionEnabled=false --quiet >/dev/null 2>&1 &
node --max-old-space-size=96 /app/dist/src/server.js &
wait -n
exit 1
