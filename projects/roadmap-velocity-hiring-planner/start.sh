#!/bin/sh
# Starts a private MariaDB inside the container unless DATABASE_CONNECTION points elsewhere.
set -eu
if [ -z "${DATABASE_CONNECTION:-}" ]; then
  data=/tmp/db/data sock=/tmp/db/mysql.sock
  # /tmp can be a 64 MB tmpfs, far less than the default InnoDB redo log.
  small="--innodb-log-file-size=4M --innodb-data-file-path=ibdata1:10M:autoextend --innodb-temp-data-file-path=ibtmp1:4M:autoextend --innodb-undo-tablespaces=0 --innodb-autoextend-increment=1"
  mkdir -p /tmp/db
  [ -d "$data" ] || mariadb-install-db --no-defaults --datadir="$data" --auth-root-authentication-method=normal $small >/dev/null
  mariadbd --no-defaults --datadir="$data" --socket="$sock" --skip-networking --skip-log-bin \
    --innodb-buffer-pool-size=16M $small --performance-schema=OFF --max-connections=30 &
  until mariadb-admin --no-defaults -uroot -S "$sock" ping >/dev/null 2>&1; do sleep 0.3; done
  mariadb --no-defaults -uroot -S "$sock" -e "CREATE DATABASE IF NOT EXISTS planner;
    CREATE USER IF NOT EXISTS 'app'@'localhost' IDENTIFIED VIA unix_socket;
    GRANT ALL ON planner.* TO 'app'@'localhost';"
  export DATABASE_CONNECTION="Server=$sock;Protocol=Unix;User ID=app;Database=planner"
fi
exec dotnet Planner.dll
