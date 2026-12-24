# ci-tools: rust node
# The tests start and kill their own ClickHouse, so they need the binary and not a service.
image=clickhouse/clickhouse-server:24.8.14.39
id=$(docker create --label "$label" "$image")
docker cp "$id:/usr/bin/clickhouse" "$scratch/clickhouse"
docker rm "$id" >/dev/null
export CLICKHOUSE_BIN="$scratch/clickhouse"
ci_default
