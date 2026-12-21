# multi-tenant-stream-platform-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A stream-processing platform that several teams build on has to do three things well: keep window state correct when a worker dies, stop one team's traffic burst from slowing everyone else, and tell the on-call engineer which of those is happening. This desk runs each one on a seeded stream of live-shopping bid events, with event-time windows and watermarks, and shows the decision the platform makes and the reason.

## Try this (about 4 minutes)

1. **Crash a job mid-window.** Three recovery policies run against the same crash. Restarting at the newest offset loses open windows. Replaying from the start with an append-only sink writes finished windows twice. Checkpointing restores state, watermark and read offset, truncates the sink to the snapshot and ends with output identical to a run that never crashed.
2. **Noisy neighbour.** One tenant sends five times its normal rate for 20 seconds. On a shared pool all three tenants breach their lag objective and all three are paged. With reserved quotas only the tenant that caused it breaches, and only its owner is paged.
3. **What ML and product read.** One sink feeds a per-seller feature table and a per-window dashboard, and the two reconcile. A table then picks, for six workloads, whether Flink is the right tool or a consumer service, a small database or a warehouse job is, and what would change the answer.
4. **Terraform review.** A new tenant's stream app arrives with checkpointing off, a one-replica topic, a wildcard IAM policy, no alarms and no tenant tag. The review blocks it and says how to fix each. The complete version is approved.

## Why it is built this way

- **Code decides.** Window results, reconciliation against a no-crash run, lag, burn rates, alert routing, tool choice and Terraform findings are computed by tested code.
- **Correctness is measured against a baseline.** Every recovery policy is scored on correct, wrong, missing and duplicate windows against the run without a crash.
- **It can say nothing.** With no burst nobody is paged; a complete Terraform change gets no findings.
- **Honest limits.** The engine is a small single-process model of windowing, watermarks and checkpoints, not a distributed runtime. Capacity, quotas and the stream are synthetic. Alert windows are simulated seconds, so the 14.4x threshold is borrowed from the usual multiwindow rule, not tuned.

## Run locally

```bash
cd projects/multi-tenant-stream-platform-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8081
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no database, no build step. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `sim.py`: 480 events across six sellers, event-time jitter up to 6 s and about 3% stragglers delayed 25 to 45 s; seeded.
- `engine.py`: keyed 60 s tumbling windows, watermark = newest event time minus 10 s, an event whose window has closed is counted as late and not added, windows fire when the watermark passes their end. Checkpoint every 100 events captures state, watermark, late count, read offset and sink length. `reconcile` compares sink rows with the no-crash run.
- `tenancy.py`: 80 events a second shared by three tenants. `shared-fifo` serves in arrival order; `quota` reserves slots (24, 40, 16) and hands spare slots to the tenant with the oldest backlog. Lag is the age of a tenant's oldest queued batch.
- `ops.py`: 99% objective on lag within each tenant's target; burn rate over 10 and 60 simulated seconds; page only when both reach 14.4x, ticket when the long window burns above 1x.
- `serve.py`, `decide.py`: ML feature rows and product dashboard from the same closed windows; rule table for Flink against alternatives.
- `iac.py`: parses `resource` blocks of a Terraform diff; rules for checkpointing off, topic durability, wildcard IAM, missing alarms, missing tenant tag and checkpoint retention.
- API: `GET /health`, `POST /api/crash`, `POST /api/tenancy`, `GET /api/serving`, `GET /api/iac/samples`, `POST /api/iac`.
- Tests: `tests/` (each recovery policy against the no-crash run, sink truncation at several crash points, late events, determinism, burst containment, both-window paging rule, tool choice, Terraform verdicts, API paths). CI: `projects-ci`.
