#!/bin/sh
# Sets up a throwaway WordPress on SQLite, runs one made-up week through it, writes the results.
# Usage: run/wordpress.sh <wordpress-dir> <sqlite-plugin-dir> <work-dir> <week.json> <out.json>
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
core=$1 sqlite=$2 work=$3 week=$4 out=$5
site="$work/site"
rm -rf "$site" "$work/standin.sqlite"
mkdir -p "$work"
cp -a "$core" "$site"
cp -a "$sqlite" "$site/wp-content/plugins/sqlite-database-integration"
sed -e "s#{SQLITE_IMPLEMENTATION_FOLDER_PATH}#$site/wp-content/plugins/sqlite-database-integration#" \
    -e "s#{SQLITE_PLUGIN}#sqlite-database-integration/load.php#" "$sqlite/db.copy" > "$site/wp-content/db.php"
cp -a "$here/plugin/lead-matching" "$site/wp-content/plugins/lead-matching"
mkdir -p "$site/wp-content/mu-plugins" "$site/wp-content/database"
cp "$here/run/run-hooks.php" "$site/wp-content/mu-plugins/run-hooks.php"
salt=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')
cat > "$site/wp-config.php" <<PHP
<?php
define('DB_NAME', 'wordpress'); define('DB_USER', ''); define('DB_PASSWORD', ''); define('DB_HOST', '');
define('NONCE_KEY', '$salt'); define('NONCE_SALT', '$salt'); define('AUTH_KEY', '$salt'); define('AUTH_SALT', '$salt');
define('DISABLE_WP_CRON', true);
define('WP_HOME', 'http://127.0.0.1:8098'); define('WP_SITEURL', 'http://127.0.0.1:8098');
define('LM_SALESFORCE_URL', 'http://127.0.0.1:8099');
\$table_prefix = 'wp_';
if (!defined('ABSPATH')) define('ABSPATH', __DIR__ . '/');
require_once ABSPATH . 'wp-settings.php';
PHP
PHP_CLI_SERVER_WORKERS=4 php -S 127.0.0.1:8098 -t "$site" > "$work/wp.log" 2>&1 &
wp=$!
STANDIN_DB="$work/standin.sqlite" PHP_CLI_SERVER_WORKERS=3 php -S 127.0.0.1:8099 "$here/standin/index.php" > "$work/standin.log" 2>&1 &
standin=$!
trap 'kill $wp $standin 2>/dev/null || true' EXIT
sleep 1
timeout 60 php "$here/run/install.php" "$site"
timeout 280 php "$here/run/run.php" "$site" "$week" "$out"
