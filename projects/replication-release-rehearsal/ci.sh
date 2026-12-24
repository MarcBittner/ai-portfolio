# Change capture needs wal_level=logical, which the shared postgres service does not set.
ci_container 5432 "pg_isready -h 127.0.0.1 -U postgres -d app" \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=app postgres:17 -c wal_level=logical
export DATABASE_URL="postgres://postgres:postgres@127.0.0.1:$CI_PORT/app"
ci_python
