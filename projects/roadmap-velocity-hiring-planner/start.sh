#!/bin/sh
# Starts a private MariaDB inside the container unless DATABASE_CONNECTION points elsewhere.
set -eu
if [ -z "${DATABASE_CONNECTION:-}" ]; then
  data=/tmp/db/data sock=/tmp/db/mysql.sock
  [ -d "$data" ] || mariadb-install-db --no-defaults --datadir="$data" --auth-root-authentication-method=normal >/dev/null
  mariadbd --no-defaults --datadir="$data" --socket="$sock" --skip-networking --skip-log-bin \
    --innodb-buffer-pool-size=16M --innodb-log-file-size=8M --performance-schema=OFF --max-connections=30 &
  until mariadb-admin --no-defaults -uroot -S "$sock" ping >/dev/null 2>&1; do sleep 0.3; done
  mariadb --no-defaults -uroot -S "$sock" -e "CREATE DATABASE IF NOT EXISTS planner;
    CREATE USER IF NOT EXISTS 'app'@'localhost' IDENTIFIED VIA unix_socket;
    GRANT ALL ON planner.* TO 'app'@'localhost';"
  export DATABASE_CONNECTION="Server=$sock;Protocol=Unix;User ID=app;Database=planner"
fi
exec dotnet Planner.dll
