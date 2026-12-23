FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-interaction --no-autoloader
COPY src/ src/
RUN composer dump-autoload --no-dev --optimize

FROM php:8.3-fpm-alpine
RUN apk add --no-cache nginx
WORKDIR /app
COPY --from=vendor /app/vendor vendor
COPY . .
COPY --from=vendor /app/vendor vendor
USER www-data
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
