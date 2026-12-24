FROM wordpress:7.2-php8.3-apache
RUN apt-get update && apt-get install -y --no-install-recommends mariadb-server && rm -rf /var/lib/apt/lists/* /var/lib/mysql
WORKDIR /var/www/html
RUN cp -a /usr/src/wordpress/. . \
  && rm -rf wp-content/plugins/* wp-content/themes/* readme.html license.txt \
  && ln -s /tmp/keeper-built wp-content/keeper-built \
  && printf 'memory_limit=64M\nopcache.memory_consumption=48\nopcache.max_accelerated_files=4000\nexpose_php=Off\ndisplay_errors=Off\nlog_errors=On\n' > /usr/local/etc/php/conf.d/zz-keeper.ini
COPY server/wp-config.php server/health.php ./
COPY server/keeper-preview.php wp-content/mu-plugins/
COPY plugin/ wp-content/plugins/theme-update-keeper/
COPY sample/ wp-content/plugins/theme-update-keeper/sample/
COPY sample/live/ wp-content/themes/harbor-live/
COPY sample/new/ wp-content/themes/harbor/
COPY server/apache.conf server/apache2.conf server/my.cnf server/install.php /opt/
COPY start.sh /opt/start.sh
RUN useradd --uid 1001 --create-home app && mkdir /opt/db && chown app /opt/db
USER app
RUN mariadb-install-db --defaults-file=/opt/my.cnf --datadir=/opt/db --auth-root-authentication-method=normal --skip-test-db >/dev/null \
  && mkdir -p /tmp/keeper-built \
  && { mariadbd --defaults-file=/opt/my.cnf --datadir=/opt/db & } \
  && until [ -S /tmp/mysql.sock ]; do sleep 0.2; done \
  && mariadb -S /tmp/mysql.sock -u root -e "CREATE DATABASE wp; CREATE USER wp@localhost; GRANT ALL ON wp.* TO wp@localhost" \
  && php /opt/install.php \
  && mariadb-admin -S /tmp/mysql.sock -u root shutdown && wait && rm -rf /tmp/mysql.* /tmp/keeper-built
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/opt/start.sh"]
