#!/bin/sh
rm -rf /tmp/release-gate-state.json* /tmp/drill-*
php-fpm -D -y /app/fpm.conf
exec nginx -e /dev/stderr -c /app/nginx.conf -g 'daemon off;'
