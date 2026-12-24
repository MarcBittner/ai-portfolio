FROM node:22-slim AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-autoloader --prefer-dist --no-interaction
COPY app/ app/
COPY samples/ samples/
RUN composer dump-autoload --no-dev --optimize --no-scripts

FROM php:8.4-cli-alpine
WORKDIR /app
RUN php -r 'exit(extension_loaded("pdo_sqlite") ? 0 : 1);'
COPY --from=vendor /app/vendor vendor/
COPY app/ app/
COPY samples/ samples/
COPY bootstrap/ bootstrap/
COPY config/ config/
COPY routes/ routes/
COPY public/ public/
COPY --from=web /src/public/app public/app/
COPY start.sh ./
ENV APP_ENV=production APP_DEBUG=false LOG_CHANNEL=stderr PORT=8080 LARAVEL_STORAGE_PATH=/tmp/storage PHP_CLI_SERVER_WORKERS=4
USER www-data
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
