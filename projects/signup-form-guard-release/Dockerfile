FROM node:22-alpine AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-autoloader --no-scripts --ignore-platform-reqs
COPY app/ app/
RUN composer dump-autoload --no-dev --classmap-authoritative --no-scripts

FROM php:8.3-cli-alpine
RUN apk add --no-cache postgresql17 postgresql17-client libpq \
    && apk add --no-cache --virtual .build postgresql17-dev \
    && docker-php-ext-install pdo_pgsql pcntl opcache \
    && apk del .build
WORKDIR /app
COPY artisan composer.json ./
COPY app/ app/
COPY bootstrap/ bootstrap/
COPY config/ config/
COPY database/ database/
COPY routes/ routes/
COPY storage/ storage/
COPY docker/ docker/
COPY public/index.php public/index.php
COPY --from=vendor /app/vendor vendor
COPY --from=web /app/public/ public/
ENV PORT=8080 APP_ENV=production APP_DEBUG=false LOG_CHANNEL=stderr CACHE_STORE=array DB_HOST=127.0.0.1 PHP_CLI_SERVER_WORKERS=3
RUN mkdir -p /run/postgresql && chown -R postgres /app /run/postgresql
USER postgres
RUN php artisan package:discover -q && php artisan config:cache -q && sh docker/make-db.sh
EXPOSE 8080
CMD ["sh", "docker/start.sh"]
