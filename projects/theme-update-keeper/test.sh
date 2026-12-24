#!/bin/sh
# Tests the code and the running shop. Start the container first; SITE_URL says where it is.
set -e
cd "$(dirname "$0")"
export SITE_URL="${SITE_URL:-http://localhost:8080}"
composer install --no-interaction --quiet
for try in $(seq 30); do curl -sf "$SITE_URL/health" >/dev/null && break; sleep 1; done
exec vendor/bin/phpunit
