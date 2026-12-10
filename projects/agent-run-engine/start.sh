#!/usr/bin/env bash
# mongod listens on loopback only; if either process exits the container exits and is restarted.
mongod --dbpath /data/db --bind_ip 127.0.0.1 --nounixsocket --wiredTigerCacheSizeGB 0.25 --quiet >/dev/null 2>&1 &
/opt/venv/bin/uvicorn agentengine.api:app --host 0.0.0.0 --port "${PORT}" &
wait -n
exit 1
