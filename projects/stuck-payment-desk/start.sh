#!/bin/sh
set -e
# A restarted container must not trip over the last run's data folder.
rm -rf /tmp/mysql /tmp/mysql.sock
mariadb-install-db --no-defaults --datadir=/tmp/mysql --auth-root-authentication-method=normal --skip-test-db >/dev/null
printf "CREATE DATABASE app;\nCREATE USER 'app'@'127.0.0.1' IDENTIFIED BY 'app';\nGRANT ALL ON app.* TO 'app'@'127.0.0.1';\n" >/tmp/init.sql
mariadbd --no-defaults --datadir=/tmp/mysql --socket=/tmp/mysql.sock --bind-address=127.0.0.1 --port=3306 \
  --init-file=/tmp/init.sql --skip-name-resolve --performance-schema=OFF --innodb-buffer-pool-size=24M \
  --innodb-log-file-size=16M --innodb-flush-log-at-trx-commit=2 --key-buffer-size=1M --max-connections=30 &
redis-server --bind 127.0.0.1 --port 6379 --save '' --appendonly no --maxmemory 16mb --maxmemory-policy volatile-lru --dir /tmp &
exec /usr/local/bin/app
