# Postgres pod tuning desk

Checks one Postgres instance's settings against its Kubernetes pod size and its counters.
It gives the reason for each change, the `ALTER SYSTEM` script, and whether a restart is needed.
You can also paste rows from `pg_settings`.

**Live:** https://pg-tuning-desk.demo.tanglement.ai

All instances and numbers are made up. The rules are common starting points, not a benchmark,
and the tool does not connect to a database.

## Run

    go run ./cmd/tuningdesk    # http://localhost:8080
    go test ./...

Go standard library only; one static binary.

## The memory estimate

`shared_buffers + 3 x maintenance_work_mem + peak connections x (10 MB + 2 x work_mem)`.
The 10 MB per backend and two sort or hash nodes per query are assumptions; a real plan can use more.

## API

| Route | Body | Answer |
| --- | --- | --- |
| `GET /api/fleet` | | the sample instances |
| `POST /api/analyze` | one instance | findings, proposed values, SQL |
| `POST /api/parse` | `{"text": "...", "settings": {...}}` | settings read from the pasted rows |
