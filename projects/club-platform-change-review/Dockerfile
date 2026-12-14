FROM composer:2 AS deps
WORKDIR /app
COPY composer.json ./
RUN composer install --no-dev --no-interaction --prefer-dist --optimize-autoloader --ignore-platform-reqs

FROM php:8.3-cli-alpine
WORKDIR /app
COPY --from=deps /app/vendor ./vendor
COPY composer.json ./
COPY src ./src
COPY public ./public
ENV PORT=8080
EXPOSE 8080
USER nobody
CMD ["sh", "-c", "exec php -d display_errors=0 -d opcache.enable_cli=0 -S 0.0.0.0:${PORT} -t public public/index.php"]
