#!/bin/bash
# Installs a fresh site on a throwaway SQLite database on every start, then serves it.
set -e
cd /var/www/html
wp() { command wp --allow-root --path=/var/www/html "$@"; }
rm -rf wp-content/database
head -c 48 /dev/urandom | base64 -w0 >/var/www/salt
wp core install --url=http://localhost --title="The Daily Fixture" --admin_user=desk \
	--admin_password="$(head -c 24 /dev/urandom | base64)" --admin_email=desk@example.invalid --skip-email >/dev/null
wp theme activate slot-bench-news >/dev/null
wp plugin activate publisher-ad-slot-blocks >/dev/null
wp eval-file /opt/seed.php >/dev/null
chown -R www-data:www-data wp-content/database
sed -i "s/^Listen .*/Listen ${PORT:-8080}/" /etc/apache2/ports.conf
sed -i "s/<VirtualHost \*:[0-9]*>/<VirtualHost *:${PORT:-8080}>/" /etc/apache2/sites-enabled/000-default.conf
exec apache2-foreground
