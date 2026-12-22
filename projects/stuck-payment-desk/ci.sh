# ci-tools: go
ci_container 3306 "healthcheck.sh --connect --innodb_initialized" -e MARIADB_ROOT_PASSWORD=ci -e MARIADB_DATABASE=app mariadb:11
export MYSQL_DSN="root:ci@tcp(127.0.0.1:$CI_PORT)/app"
ci_default
