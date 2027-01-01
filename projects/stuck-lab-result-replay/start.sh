#!/bin/sh
# One container: PostgreSQL, a Kafka broker in KRaft mode and the API, which starts the consumer processes.
set -e
rm -rf /tmp/pg /tmp/kafka /tmp/kafka-conf
mkdir -p /tmp/kafka-conf
# Hosts may mount the image read-only, so the database runs from a writable copy.
cp -a /home/app/pg /tmp/pg
/usr/lib/postgresql/17/bin/pg_ctl -D /tmp/pg -w -l /tmp/postgres.log \
  -o "-k /tmp -c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=30 -c fsync=off -c jit=off -c min_wal_size=32MB -c max_wal_size=64MB" start >/dev/null
CLUSTER_ID=5L6g3nShT-eMCtK--X86sw /opt/kafka/kafka.Kafka setup \
  --default-configs-dir /opt/kafka/defaults --mounted-configs-dir /tmp/none --final-configs-dir /tmp/kafka-conf >/dev/null
/opt/kafka/kafka.Kafka start --config /tmp/kafka-conf/server.properties \
  -Dlog4j2.configurationFile=file:/opt/kafka/console.yaml -Dkafka.logs.dir=/tmp/kafka-logs -Xmx96m &
exec /opt/java/bin/java -Xms24m -Xmx64m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Xss512k -cp '/app/lib/*' labfeed.Main
