# ci-tools: node
# PHPUnit runs twice, on SQLite and on MariaDB, so the delivery SQL is checked on the database it ships with.
composer install --no-interaction --prefer-dist --ignore-platform-reqs
ci_container 3306 "healthcheck.sh --connect --innodb_initialized" \
  -e MARIADB_ROOT_PASSWORD=ci-only -e MARIADB_DATABASE=app mariadb:11
docker run --rm --label "$label" --network host -v "$PWD:/app:ro" -w /app -e PORT="$CI_PORT" php:8.3-cli sh -ec '
  docker-php-ext-install pdo_mysql >/dev/null
  vendor/bin/phpunit --do-not-cache-result
  DB_CONNECTION=mariadb DB_HOST=127.0.0.1 DB_PORT=$PORT DB_DATABASE=app DB_USERNAME=root DB_PASSWORD=ci-only vendor/bin/phpunit --do-not-cache-result'
(cd web && ci_node)
