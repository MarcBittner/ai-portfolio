FROM node:22-alpine AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM composer:2 AS deps
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-scripts --no-autoloader --ignore-platform-reqs
COPY . .
RUN composer dump-autoload --no-dev --optimize --no-scripts

FROM php:8.3-apache
RUN apt-get update \
    && apt-get install -y --no-install-recommends mariadb-server \
    && rm -rf /var/lib/apt/lists/* /var/lib/mysql \
    && docker-php-ext-install pdo_mysql opcache \
    && a2enmod rewrite headers \
    && cp "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini"
WORKDIR /app
COPY --from=deps /app ./
COPY --from=web /app/public/app ./public/app
COPY docker/apache.conf /etc/apache2/sites-available/000-default.conf
COPY docker/mpm.conf /etc/apache2/mods-available/mpm_prefork.conf
RUN echo 'Listen ${PORT}' > /etc/apache2/ports.conf \
    && chown -R www-data:www-data storage bootstrap/cache /var/run/apache2 /var/lock/apache2
ENV PORT=8080
EXPOSE 8080
USER www-data
CMD ["sh", "docker/start.sh"]
