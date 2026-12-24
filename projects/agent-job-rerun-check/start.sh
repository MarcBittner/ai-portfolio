#!/bin/sh
# Laravel writes its package list and compiled views; the image itself stays read-only.
set -e
export LARAVEL_STORAGE_PATH="${LARAVEL_STORAGE_PATH:-${TMPDIR:-/tmp}/storage}"
export APP_PACKAGES_CACHE="$LARAVEL_STORAGE_PATH/packages.php" APP_SERVICES_CACHE="$LARAVEL_STORAGE_PATH/services.php"
rm -rf "$LARAVEL_STORAGE_PATH"
mkdir -p "$LARAVEL_STORAGE_PATH/framework/views" "$LARAVEL_STORAGE_PATH/framework/cache" "$LARAVEL_STORAGE_PATH/logs"
exec php -d memory_limit=96M -S "0.0.0.0:${PORT:-8080}" -t public public/index.php
