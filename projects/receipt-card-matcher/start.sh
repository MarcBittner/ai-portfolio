#!/bin/sh
set -e
rm -f "${DB_PATH:-/tmp/receipts.db}"
php /app/src/seed-cli.php
export PHP_CLI_SERVER_WORKERS=4
exec php -d display_errors=0 -S "0.0.0.0:${PORT:-8080}" -t /app/public /app/public/index.php
