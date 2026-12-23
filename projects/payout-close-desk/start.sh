#!/bin/sh
set -e
if [ -z "$MYSQL_DSN" ]; then
  # The demo database is throwaway; a leftover folder would stop a restart.
  rm -rf /tmp/db /tmp/mysql.sock
  mariadb-install-db --datadir=/tmp/db --skip-test-db --auth-root-authentication-method=normal >/dev/null
  echo 'CREATE DATABASE books;' >/tmp/init.sql
  mariadbd --datadir=/tmp/db --socket=/tmp/mysql.sock --skip-networking --init-file=/tmp/init.sql \
    --innodb-buffer-pool-size=16M --innodb-log-file-size=8M --performance-schema=OFF --max-connections=12 &
fi
exec /app/server
