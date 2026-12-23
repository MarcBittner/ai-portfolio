FROM wordpress:php8.3-apache
ENV PORT=8080
ADD --chmod=644 https://github.com/wp-cli/wp-cli/releases/download/v2.12.0/wp-cli-2.12.0.phar /usr/local/bin/wp.phar
ADD --chmod=644 https://downloads.wordpress.org/plugin/sqlite-database-integration.2.2.3.zip /tmp/sqlite.zip
RUN set -eux; \
    apt-get update; apt-get install -y --no-install-recommends unzip; rm -rf /var/lib/apt/lists/*; \
    rm -rf /var/www/html; cp -a /usr/src/wordpress /var/www/html; \
    rm -rf /var/www/html/wp-content/plugins/*; \
    unzip -q /tmp/sqlite.zip -d /var/www/html/wp-content/plugins; rm /tmp/sqlite.zip; \
    cp /var/www/html/wp-content/plugins/sqlite-database-integration/db.copy /var/www/html/wp-content/db.php; \
    sed -i "s#{SQLITE_IMPLEMENTATION_FOLDER_PATH}#/var/www/html/wp-content/plugins/sqlite-database-integration#; s#{SQLITE_PLUGIN}#sqlite-database-integration/load.php#" /var/www/html/wp-content/db.php; \
    sed -i 's/^Listen 80$/Listen ${PORT}/' /etc/apache2/ports.conf
COPY docker/wp-config.php /var/www/html/wp-config.php
COPY docker/apache.conf /etc/apache2/sites-available/000-default.conf
COPY plugin /var/www/html/wp-content/plugins/search-gate
COPY theme /var/www/html/wp-content/themes/helmstack
RUN set -eux; cd /var/www/html; \
    head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > /etc/wp-secret; chmod 644 /etc/wp-secret; \
    wp() { php /usr/local/bin/wp.phar --allow-root "$@"; }; \
    wp core install --url=http://localhost --title=Helmstack --admin_user=build --admin_password="$(head -c 24 /dev/urandom | base64)" --admin_email=build@helmstack.example --skip-email; \
    wp theme activate helmstack; \
    wp plugin activate search-gate; \
    wp eval 'gate_seed();'; \
    chown -R www-data:www-data wp-content
EXPOSE 8080
ENTRYPOINT []
CMD ["apache2-foreground"]
