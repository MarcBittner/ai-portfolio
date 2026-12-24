FROM composer:2 AS deps
WORKDIR /srv
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --no-progress

FROM php:8.3-apache
WORKDIR /srv
COPY --from=deps /srv/vendor vendor
COPY --from=deps /srv/web web
COPY config config
COPY data data
COPY web web
COPY docker/apache.conf /etc/apache2/sites-enabled/000-default.conf
COPY docker/seed.php /opt/seed.php
ENV PORT=8080
RUN set -e; \
	echo 'Listen ${PORT}' > /etc/apache2/ports.conf; \
	plugin=/srv/web/app/plugins/sqlite-database-integration; \
	sed "s#{SQLITE_IMPLEMENTATION_FOLDER_PATH}#$plugin#; s#{SQLITE_PLUGIN}#sqlite-database-integration/load.php#" $plugin/db.copy > web/app/db.php; \
	mkdir db; head -c 48 /dev/urandom | base64 > salt; \
	php /opt/seed.php; \
	chown -R www-data:www-data db; chmod 644 salt
EXPOSE 8080
