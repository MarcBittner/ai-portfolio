FROM wordpress:php8.3-apache
RUN set -e; \
	curl -fsSL -o /usr/local/bin/wp https://github.com/wp-cli/wp-cli/releases/download/v2.12.0/wp-cli-2.12.0.phar; \
	chmod +x /usr/local/bin/wp; \
	cp -a /usr/src/wordpress/. /var/www/html/; \
	curl -fsSL -o /tmp/sqlite.tgz https://github.com/WordPress/sqlite-database-integration/archive/refs/tags/v2.1.16.tar.gz; \
	mkdir -p /var/www/html/wp-content/plugins/sqlite-database-integration; \
	tar -xzf /tmp/sqlite.tgz --strip-components=1 -C /var/www/html/wp-content/plugins/sqlite-database-integration; \
	cp /var/www/html/wp-content/plugins/sqlite-database-integration/db.copy /var/www/html/wp-content/db.php; \
	sed -i "s#{SQLITE_IMPLEMENTATION_FOLDER_PATH}#/var/www/html/wp-content/plugins/sqlite-database-integration#; s#{SQLITE_PLUGIN}#sqlite-database-integration/load.php#" /var/www/html/wp-content/db.php; \
	rm /tmp/sqlite.tgz
COPY docker/wp-config.php docker/health.php /var/www/html/
COPY docker/apache.conf /etc/apache2/conf-enabled/zz-demo.conf
COPY docker/seed.php /opt/seed.php
COPY docker/start.sh /usr/local/bin/start-demo
COPY plugin /var/www/html/wp-content/plugins/publisher-ad-slot-blocks
COPY theme /var/www/html/wp-content/themes/slot-bench-news
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT []
CMD ["bash", "/usr/local/bin/start-demo"]
