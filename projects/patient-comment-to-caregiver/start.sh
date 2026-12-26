#!/bin/sh
# The demo carries its own MySQL-compatible server; set DATABASE_URL to use another one.
set -e
if [ -z "$DATABASE_URL" ]; then
  d="${TMPDIR:-/tmp}/db"
  # A restarted container must not trip over the last run's data folder.
  rm -rf "$d" "$d.sock" "$d.sql"
cp -a /db-template "$d"
  printf "CREATE DATABASE app CHARACTER SET utf8mb4;\nCREATE USER 'app'@'127.0.0.1' IDENTIFIED BY 'app';\nGRANT ALL ON app.* TO 'app'@'127.0.0.1';\n" >"$d.sql"
  mariadbd --no-defaults --datadir="$d" --socket="$d.sock" --bind-address=127.0.0.1 --port=3306 \
    --init-file="$d.sql" --skip-name-resolve --performance-schema=OFF --innodb-buffer-pool-size=24M \
    --innodb-log-file-size=16M --innodb-flush-log-at-trx-commit=2 --key-buffer-size=1M --max-connections=30 &
  export DATABASE_URL="mysql://app:app@127.0.0.1:3306/app"
fi
exec node --max-old-space-size=96 dist/server/main.js
