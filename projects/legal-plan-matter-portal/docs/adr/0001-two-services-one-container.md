# ADR 0001: two services, one container, one database

Status: accepted (demo)

## Context

The service has to show three things at once: a React front end on a Django/Python API with PostgreSQL, external
systems reached as a microservice over HTTP, and a deployment that fits a single small always-on container with a
bounded memory budget.

## Decision

- The Django REST API and the connector microservice run as two separate processes in one container, on two ports
  (`:8080` public, `:8090` on loopback). The connector is the only code that knows the external systems' payloads.
- PostgreSQL runs as a third process in the same container on a unix socket, tuned small (16 MB shared buffers, no
  autovacuum, fsync off for the disposable demo data store). `DATABASE_URL` points Django at it.
- Retries, timeouts and the integration event log live in the Django client, not in the connector, so a retry is
  recorded with the same request id as the original call and the UI can show every attempt.
- The connector is stateless and deterministic: fault injection rides on the request (`simulate_fault`) and the retry
  header, so a replay produces the same trace without hidden state.

## Consequences

- The demo exercises a real network boundary between services and still deploys as one container with one health
  probe and no external database service.
- Memory is shared between Python (gunicorn, one worker), PostgreSQL and the connector; a larger workload would split
  them onto separate hosts or managed services, which is what the production AWS deployment would do (ECS services
  behind an ALB, RDS for PostgreSQL).
- A database failure is visible at `/health` (503) because the probe runs `select 1`, so a broken deploy is not
  reported as healthy.
