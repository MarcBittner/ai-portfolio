# Sensor telemetry platform

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live demo: https://sensor-telemetry-platform-demo.tanglement.ai

A working cloud platform for connected environmental field stations: CO₂, CH₄, N₂O, air temperature, soil moisture and PAR readings arrive from 24 simulated stations over ten days. The demo covers the three parts of a connected-product platform: event-driven ingestion into a time-series store with retries, deduplication, derived rollups, retention and a dead-letter path; a scoped backend API with a hash-chained audit log; and an AWS reference architecture as Terraform, where each change is checked for blast radius before it is applied and each CI/CD release plan is gated by policy.

## What you see

1. **Ingest a day of field traffic.** 5,781 events replay through the pipeline: 5,764 accepted (34,584 readings stored), 12 duplicate replays dropped by `(device_id, seq)` idempotency, and 5 quarantined to the dead-letter queue with reasons (schema invalid, value out of range, stale over 7 days, timestamp in the future). Four backlog messages from a cellular outage are accepted and flagged late. The SLOs and the error budget are computed from this traffic.
2. **Query the time series.** Pick a station, metric and bucket (`raw`, `1h` hourly rollup, `1d` daily rollup). A chart and table show per-bucket count, min, max and average over the retention window in force.
3. **Access, retention and audit.** Roles limit what the API returns: a partner gets pseudonymized station ids and daily aggregates only, and cannot export or change retention. Preview a retention change (raw 3 days, hourly 5 days, daily 30 days) to see how many rows each tier would expire. Applying as analyst is refused and recorded; applying as admin drops those rows and records the change. The audit log chains each entry's hash to the one before it; any edit breaks the chain.
4. **Review the AWS platform.** The reference architecture (IoT certificates, Kinesis stream, Lambda consumer with an SQS dead-letter queue, Timestream with a customer-managed key, DynamoDB device registry, API Gateway, S3 archive, CloudWatch alarms) is generated as Terraform. Findings name the gaps. Opening "Enforce the API authorizer today" shows it is blocked: 3 partner integrations still send legacy keys. The safer path adds the authorizer in report-only mode at 50 rps first; after it is approved and applied, enforcing passes. Every apply re-checks the blast radius, needs a named approval and is logged.
5. **Gate a release plan in CI/CD.** An unsafe release (tests skipped, image on `:latest`, wildcard IAM, no alarm, no retention limit) is blocked by policy with the line number and fix for each finding. The same release with the guardrails met passes.

AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead. Code computes every number and verdict; a model reply is dropped if it states a figure the code did not compute.

## Quick start

    pip install -e ".[dev]"
    pytest -q
    ruff check src tests
    PYTHONPATH=src uvicorn sensor_platform.api:app --port 8080

## Why it is built this way

- **Idempotent, event-driven ingestion.** Gateways deliver at least once, so the pipeline deduplicates on `(device_id, seq)`, retries transient handler failures up to three attempts, and sends exhausted or invalid records to a dead-letter queue with the reason. Hourly and daily aggregates are derived as readings arrive, so queries over long windows do not rescan raw data.
- **Retention is a policy, not a query filter.** Applying a retention policy drops raw points, hourly buckets and daily buckets on their own cutoffs, and the preview shows exactly what would expire before anything is removed. Audit data is append-only and hash-chained.
- **Architecture decisions are code.** The platform state drives both the findings and the generated Terraform, so an applied fix removes the finding and changes the infrastructure file in the same step. Each proposal carries a blast-radius check; blocked ones carry a smaller alternative.
- **Policy as code for releases.** The plan reviewer works on Terraform plan text: stateful replaces, mutable image tags, skipped tests, wildcard IAM, plaintext secrets, missing retention and dropped alarms are held before apply.

## Technical details

- Python 3.11, FastAPI, one container, no database; state is in memory per browser session and all data is synthetic and deterministic (seed 7).
- `telemetry.py`: schema validation, ingest with retries and DLQ, raw/hourly/daily stores, query, retention preview/apply, SLOs (ingest success 99%, DLQ rate 1%, p95 lag 120 s, error budget) and the fleet traffic generator.
- `platform_review.py`: AWS reference state, findings with diffs and blast-radius checks, simulated apply, generated Terraform, control summary.
- `planreview.py`: release plan rules and sample plans. `audit.py`: hash-chained log. `explain.py` + `llm.py`: shared gateway client; model text is kept only if every number in it appears in the computed facts.
- API: `POST /api/simulate`, `POST /api/ingest`, `GET /api/fleet`, `POST /api/timeseries`, `POST /api/export`, `POST /api/retention/preview`, `POST /api/retention/apply`, `GET /api/audit`, `GET/POST /api/platform*`, `GET /api/pipeline/samples`, `POST /api/pipeline/review`, `GET /health`.
