#!/bin/sh
set -e
/opt/spanner/gateway_main --hostname 127.0.0.1 >/dev/null 2>&1 &
# Capped so the whole demo fits in 512 MB.
java -Xms16m -Xmx96m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -jar /opt/pubsub/cloud-pubsub-emulator-*.jar \
  --host=127.0.0.1 --port=8085 >/dev/null 2>&1 &
exec uvicorn dropday.app:app --host 0.0.0.0 --port "$PORT"
