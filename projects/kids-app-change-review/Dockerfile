FROM node:22-alpine AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-autoloader
COPY src/ src/
RUN composer dump-autoload --no-dev --classmap-authoritative

FROM php:8.3-cli-alpine
WORKDIR /app
COPY --from=vendor /app/vendor vendor
COPY composer.json ./
COPY src/ src/
COPY public/ public/
COPY samples/ samples/
COPY --from=web /app/public/ public/
RUN mkdir var && chown www-data var
USER www-data
ENV PORT=8080 PHP_CLI_SERVER_WORKERS=4
EXPOSE 8080
CMD ["sh", "-c", "exec php -S 0.0.0.0:${PORT} -t public public/index.php"]
