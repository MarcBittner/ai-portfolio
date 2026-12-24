#!/bin/sh
# The demo carries its own database and broker. Set MARIADB_URL and MQTT_URL to use others.
set -e
if [ -z "$MARIADB_URL" ]; then
  # Hosts may mount the image read-only, and a restart must not trip over the last run's data.
  rm -rf /tmp/db /tmp/db.sock && cp -a /home/app/db /tmp/db
  printf "CREATE DATABASE app;\nCREATE USER 'app'@'127.0.0.1' IDENTIFIED BY 'app';\nGRANT ALL ON app.* TO 'app'@'127.0.0.1';\n" >/tmp/init.sql
  # Without its database the app would answer /health and nothing else. So it stops, and the next start is a fresh one.
  (mariadbd --no-defaults --datadir=/tmp/db --socket=/tmp/db.sock --pid-file=/tmp/db.pid --bind-address=127.0.0.1 --init-file=/tmp/init.sql \
    --skip-name-resolve --skip-log-bin --performance-schema=OFF --innodb-buffer-pool-size=8M --innodb-log-file-size=4M \
    --innodb-data-file-path=ibdata1:5M:autoextend --innodb-temp-data-file-path=ibtmp1:3M:autoextend --innodb-undo-tablespaces=0 --innodb-autoextend-increment=1 \
    --innodb-log-buffer-size=1M --innodb-flush-log-at-trx-commit=0 --key-buffer-size=64K --aria-pagecache-buffer-size=1M \
    --query-cache-size=0 --tmp-table-size=1M --table-open-cache=60 --max-connections=12 --thread-cache-size=6 || true; kill $$ 2>/dev/null) &
  until mariadb-admin --no-defaults --socket=/tmp/db.sock -u root ping >/dev/null 2>&1; do sleep 0.2; done
  export MARIADB_URL="jdbc:mariadb://127.0.0.1:3306/app?user=app&password=app"
fi
if [ -z "$MQTT_URL" ]; then
  (while :; do mosquitto -c /app/mosquitto.conf || true; sleep 1; done) &
  export MQTT_URL="tcp://127.0.0.1:1883"
fi
export MALLOC_ARENA_MAX=1
# ArchiveRelocationMode=0 keeps the class archive at its fixed address. Moving it would copy 60 MB into private memory.
exec java -XX:+UnlockDiagnosticVMOptions -XX:ArchiveRelocationMode=0 ${JAVA_EXTRA:--XX:SharedArchiveFile=/home/app/classes.jsa} -Xmx48m -Xss256k -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:ReservedCodeCacheSize=32m -XX:MaxMetaspaceSize=96m \
  -XX:MaxDirectMemorySize=8m -jar /app/app.jar
