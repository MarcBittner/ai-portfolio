#!/usr/bin/env bash
# The database is throwaway, so it starts empty: a lock file left by a killed mongod would stop a restart.
rm -rf /app/db/* /app/db/.[!.]*
mongod --dbpath /app/db --bind_ip 127.0.0.1 --nounixsocket --wiredTigerCacheSizeGB 0.25 --quiet >/dev/null 2>&1 &
node --max-old-space-size=96 src/server.ts &
wait -n
exit 1
