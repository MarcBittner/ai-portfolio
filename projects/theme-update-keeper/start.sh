#!/bin/sh
# The image may be mounted read-only and may be stopped at any time, so each start works on a fresh copy in /tmp.
set -e
export PORT="${PORT:-8080}"
rm -rf /tmp/db /tmp/keeper-built /tmp/mysql.sock /tmp/apache2.pid /tmp/apache.conf
cp -r /opt/db /tmp/db
mkdir -p /tmp/keeper-built
head -c 32 /dev/urandom | base64 > /tmp/keys
sed "s/8080/$PORT/g" /opt/apache.conf > /tmp/apache.conf
mariadbd --defaults-file=/opt/my.cnf --datadir=/tmp/db >/tmp/db.log 2>&1 &
until [ -S /tmp/mysql.sock ]; do
  kill -0 $! 2>/dev/null || { cat /tmp/db.log; exit 1; }
  sleep 0.1
done
exec apache2 -DFOREGROUND -f /opt/apache2.conf
