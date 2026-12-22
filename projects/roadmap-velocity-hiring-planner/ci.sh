# ci-tools: node
ci_container 3306 "healthcheck.sh --connect --innodb_initialized" \
  -e MARIADB_ROOT_PASSWORD=ci-only -e MARIADB_DATABASE=planner -e MARIADB_USER=planner -e MARIADB_PASSWORD=planner mariadb:11
export DATABASE_CONNECTION="Server=127.0.0.1;Port=$CI_PORT;User ID=planner;Password=planner;Database=planner"
(cd web && ci_node)
ci_dotnet
