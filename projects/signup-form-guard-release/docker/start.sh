#!/bin/sh
# The database is thrown away with the container: every start copies the one made while the image was built.
set -e
rm -rf /tmp/pg
cp -a /app/pg-made /tmp/pg
pg_ctl -D /tmp/pg -s -w -t 60 -l /dev/stderr start
trap 'kill $worker $web 2>/dev/null; pg_ctl -D /tmp/pg -s -m fast stop; exit 0' TERM INT
(while :; do php artisan queue:work --quiet --sleep=0.3 --tries=5 --timeout=60 --max-time=3600 || true; sleep 0.5; done) &
worker=$!
php -S "0.0.0.0:${PORT}" -t public public/index.php &
web=$!
wait $web
