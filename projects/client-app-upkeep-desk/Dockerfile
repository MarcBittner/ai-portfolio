FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-scripts --no-autoloader --prefer-dist --no-interaction --ignore-platform-reqs
COPY . .
RUN composer dump-autoload --no-dev --optimize

FROM php:8.3-cli-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 libpq-dev \
  && docker-php-ext-install pdo_pgsql opcache && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=vendor --chown=app /app /app
RUN mkdir -p /app/var && chown app /app/var
ENV APP_ENV=prod APP_DEBUG=0 PORT=8080
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
  && DATABASE_URL=postgresql://app@localhost/postgres?serverVersion=15 php bin/console cache:warmup
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
