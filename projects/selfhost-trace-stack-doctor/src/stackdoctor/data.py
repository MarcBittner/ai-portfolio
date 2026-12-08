"""Three invented self-hosted deployments: a clean one, a broken one, and one that has outgrown its worker pool."""

from __future__ import annotations

_HEALTHY = """\
services:
  web:
    image: example/trace-web:3.4.1
    ports: ["127.0.0.1:3000:3000"]
    depends_on: {worker: {condition: service_started}, clickhouse: {condition: service_healthy}, redis: {condition: service_healthy}}
    environment:
      NEXTAUTH_URL: https://traces.example.org
      NEXTAUTH_SECRET: ${NEXTAUTH_SECRET}
      SALT: ${SALT}
      ENCRYPTION_KEY: ${ENCRYPTION_KEY}
      DATABASE_URL: postgresql://app:${PG_PASSWORD}@postgres:5432/app
      CLICKHOUSE_URL: http://clickhouse:8123
      CLICKHOUSE_PASSWORD: ${CH_PASSWORD}
      REDIS_HOST: redis
      REDIS_AUTH: ${REDIS_PASSWORD}
      S3_EVENT_UPLOAD_BUCKET: trace-events
    mem_limit: 1g
    healthcheck: {test: ["CMD", "wget", "-qO-", "http://localhost:3000/api/health"]}
  worker:
    image: example/trace-worker:3.4.1
    environment:
      DATABASE_URL: postgresql://app:${PG_PASSWORD}@postgres:5432/app
      CLICKHOUSE_URL: http://clickhouse:8123
      CLICKHOUSE_PASSWORD: ${CH_PASSWORD}
      REDIS_HOST: redis
      REDIS_AUTH: ${REDIS_PASSWORD}
      S3_EVENT_UPLOAD_BUCKET: trace-events
    mem_limit: 1g
  clickhouse:
    image: clickhouse/clickhouse-server:24.8
    volumes: [ch-data:/var/lib/clickhouse]
    mem_limit: 4g
    healthcheck: {test: ["CMD", "wget", "-qO-", "http://localhost:8123/ping"]}
  redis:
    image: redis:7.2
    command: --requirepass ${REDIS_PASSWORD} --maxmemory-policy noeviction
    mem_limit: 512m
    healthcheck: {test: ["CMD", "redis-cli", "ping"]}
  postgres:
    image: postgres:16.4
    volumes: [pg-data:/var/lib/postgresql/data]
    environment: {POSTGRES_PASSWORD: "${PG_PASSWORD}"}
    mem_limit: 1g
    healthcheck: {test: ["CMD", "pg_isready"]}
volumes: {ch-data: {}, pg-data: {}}
"""

_BROKEN = """\
services:
  web:
    image: example/trace-web:latest
    ports: ["3000:3000"]
    environment:
      NEXTAUTH_URL: http://localhost:3000
      NEXTAUTH_SECRET: mysecret
      SALT: mysalt
      ENCRYPTION_KEY: "0000000000000000000000000000000000000000000000000000000000000000"
      DATABASE_URL: postgresql://postgres:postgres@postgres:5432/postgres
      CLICKHOUSE_URL: http://clickhouse:8123
      CLICKHOUSE_PASSWORD: clickhouse
      REDIS_HOST: redis
      REDIS_AUTH: myredissecret
    depends_on: [clickhouse, redis, postgres]
  worker:
    image: example/trace-worker:latest
    environment:
      DATABASE_URL: postgresql://postgres:postgres@postgres:5432/postgres
      CLICKHOUSE_URL: http://clickhouse:8123
      CLICKHOUSE_PASSWORD: clickhouse
      REDIS_HOST: redis
      REDIS_AUTH: myredissecret
  clickhouse:
    image: clickhouse/clickhouse-server
    ports: ["8123:8123", "9000:9000"]
  redis:
    image: redis:7
    command: --requirepass myredissecret --maxmemory 256mb --maxmemory-policy allkeys-lru
  postgres:
    image: postgres:16
    ports: ["5432:5432"]
    environment: {POSTGRES_PASSWORD: postgres}
"""

_LOGS_HEALTHY = """\
web     | ready - started server on 0.0.0.0:3000
worker  | queue ingestion: concurrency 20, 0 waiting
clickhouse | Ready for connections.
"""

_LOGS_BROKEN = """\
worker  | Error: Missing key for job 41873 moveToFinished
worker  | Error: Missing key for job 41877 moveToFinished
clickhouse | DB::Exception: Memory limit (total) exceeded: would use 14.12 GiB (MEMORY_LIMIT_EXCEEDED), Code: 241
worker  | ClickHouseError: Too many parts (305). Merges are processing significantly slower than inserts. Code: 252
web     | ready - started server on 0.0.0.0:3000
"""

_LOGS_GROWN = """\
worker  | ingestion queue waiting: 182044, oldest job 41 s
worker  | cpu 91% on all 6 tasks
web     | POST /api/public/ingestion 200 p95 2.1 s
"""

_GROWN = _HEALTHY

SCENARIOS = {
    "healthy": {
        "id": "healthy", "name": "Healthy single node", "situation": "Clean install on one box; no complaints, nothing to fix.",
        "who": "a startup evaluating the stack", "compose": _HEALTHY, "logs": _LOGS_HEALTHY,
        "profile": {"events_month": 40_000_000, "peak_factor": 3, "running_tasks": 1},
    },
    "broken": {
        "id": "broken", "name": "Events vanishing after a restart", "situation": "A team's traces go missing and the database falls over under load; they pasted their compose file and logs.",
        "who": "a self-hosting user on the community forum", "compose": _BROKEN, "logs": _LOGS_BROKEN,
        "profile": {"events_month": 120_000_000, "peak_factor": 4, "running_tasks": 1},
    },
    "grown": {
        "id": "grown", "name": "Ten times next quarter", "situation": "Cloud ingestion lags at peak; plan the worker pool, storage and alerts for a tenfold month.",
        "who": "the infrastructure on-call lead", "compose": _GROWN, "logs": _LOGS_GROWN,
        "profile": {"events_month": 1_200_000_000, "peak_factor": 4, "running_tasks": 6},
    },
}


def scenarios() -> dict:
    return SCENARIOS


def get(sid: str) -> dict:
    return SCENARIOS[sid]
