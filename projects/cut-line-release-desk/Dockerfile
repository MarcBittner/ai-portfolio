FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM composer:2 AS deps
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --no-scripts --ignore-platform-reqs --no-autoloader
COPY src ./src
RUN composer dump-autoload --no-dev --optimize

FROM php:8.3-cli-alpine
RUN apk add --no-cache postgresql17 libpq \
 && apk add --no-cache --virtual .build postgresql17-dev libpq-dev $PHPIZE_DEPS \
 && docker-php-ext-install pdo_pgsql \
 && apk del .build
RUN adduser -D -u 1001 app
WORKDIR /app
COPY --from=deps /app/vendor ./vendor
COPY composer.json ./
COPY src ./src
COPY public ./public
COPY --from=web /web/dist ./web/dist
COPY start.sh ./
ENV PORT=8080
USER app
RUN initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
