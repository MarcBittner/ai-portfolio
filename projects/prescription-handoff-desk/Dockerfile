FROM composer:2 AS deps
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-scripts --no-autoloader --ignore-platform-reqs
COPY . .
RUN composer dump-autoload --no-dev --optimize --no-scripts

FROM php:8.3-cli-alpine
RUN apk add --no-cache postgresql17 libpq \
 && apk add --no-cache --virtual .build postgresql17-dev libpq-dev $PHPIZE_DEPS \
 && docker-php-ext-install pdo_pgsql opcache \
 && apk del .build
RUN adduser -D -u 1001 app
WORKDIR /app
COPY --from=deps --chown=app:app /app ./
USER app
RUN initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
ENV PORT=8080 APP_ENV=production APP_DEBUG=false LOG_CHANNEL=stderr LOG_STDERR_FORMATTER=Monolog\\Formatter\\JsonFormatter SESSION_DRIVER=array CACHE_STORE=array
EXPOSE 8080
CMD ["sh", "start.sh"]
