#!/bin/sh
set -e
rm -rf /tmp/db /tmp/mysql.sock /tmp/mysql.sock.lock /tmp/mysqld.pid
cp -a /opt/seed /tmp/db
echo "CREATE DATABASE IF NOT EXISTS checkins;" > /tmp/init.sql
mysqld --datadir=/tmp/db --socket=/tmp/mysql.sock --pid-file=/tmp/mysqld.pid --init-file=/tmp/init.sql \
  --bind-address=127.0.0.1 --mysqlx=OFF --skip-log-bin --performance-schema=OFF --innodb-buffer-pool-size=32M \
  --innodb-redo-log-capacity=8M --max-connections=20 --table-open-cache=100 --innodb-use-native-aio=0 &
export DATABASE_URL="mysql://root@localhost/checkins?socketPath=/tmp/mysql.sock"
exec node dist/server/index.js
