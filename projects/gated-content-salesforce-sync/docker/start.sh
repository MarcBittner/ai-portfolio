#!/bin/sh
set -e
export APP_KEY="${APP_KEY:-base64:$(head -c 32 /dev/urandom | base64)}"
export APP_ENV="${APP_ENV:-production}" LOG_CHANNEL=stderr SESSION_DRIVER=file CACHE_STORE=file DB_CONNECTION=mariadb

# Without an external database the container runs its own small MariaDB; its data goes with the container.
if [ -z "$DB_HOST" ]; then
    export DB_SOCKET=/tmp/mariadb.sock DB_DATABASE=app DB_USERNAME=app DB_PASSWORD=app
    rm -rf /tmp/db /tmp/mariadb.sock /tmp/mariadb.pid
    mariadb-install-db --auth-root-authentication-method=normal --datadir=/tmp/db --skip-test-db >/dev/null
    mariadbd --datadir=/tmp/db --socket="$DB_SOCKET" --pid-file=/tmp/mariadb.pid --skip-networking \
        --innodb-use-native-aio=0 --innodb-buffer-pool-size=32M --innodb-log-file-size=16M --performance-schema=OFF --max-connections=20 &
    for _ in $(seq 60); do mariadb-admin --socket="$DB_SOCKET" ping >/dev/null 2>&1 && break; sleep 1; done
    mariadb -uroot --socket="$DB_SOCKET" -e "CREATE DATABASE app; CREATE USER app@localhost IDENTIFIED BY 'app'; GRANT ALL ON app.* TO app@localhost"
fi

php artisan migrate --force
php artisan db:seed --force
php artisan config:cache
exec apache2-foreground
