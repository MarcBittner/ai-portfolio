#!/bin/sh
# The demo carries its own MySQL; set DB_URL to use an external server instead.
set -e
if [ -z "$DB_URL" ]; then
  /usr/sbin/mysqld --no-defaults --datadir=/home/app/db --socket=/tmp/mysql.sock --pid-file=/tmp/mysql.pid \
    --bind-address=127.0.0.1 --mysqlx=OFF --secure-file-priv=NULL --skip-log-bin --skip-name-resolve --performance-schema=OFF \
    --innodb-buffer-pool-size=32M --innodb-redo-log-capacity=8M --max-connections=12 --table-open-cache=64 \
    --thread-cache-size=2 --log-error=/tmp/mysql.log &
  i=0
  until grep -q 'ready for connections' /tmp/mysql.log 2>/dev/null; do
    i=$((i + 1))
    [ $i -lt 120 ] || { cat /tmp/mysql.log; exit 1; }
    sleep 1
  done
  export DB_URL="jdbc:mysql://127.0.0.1:3306/app" DB_USER=app
fi
exec /opt/jre/bin/java -Xmx64m -Xss512k -XX:MaxMetaspaceSize=80m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -jar /app/app.jar
