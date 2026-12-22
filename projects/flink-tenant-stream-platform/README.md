# flink-tenant-stream-platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flink-tenant-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 17](https://img.shields.io/badge/java-17-blue)](https://openjdk.org/projects/jdk/17/)
[![Apache Flink 1.20](https://img.shields.io/badge/Apache%20Flink-1.20-e6526f)](https://flink.apache.org/)

A small multi-tenant stream-processing platform on **Apache Flink**, for the events of a live-commerce product: bids and orders in live shows. Three teams (bidding, machine learning, trust and safety) each run their own job with their own checkpoints and service level objectives (SLOs).

**Live:** https://flink-tenant-platform-demo.tanglement.dev (synthetic data only; the first visit after a quiet period takes a minute or two)

## Try this (about 3 minutes)

1. **Kill a job.** Press *Run failure drill*. A task fails part way, Flink restores it from the last checkpoint and replays the log. The serving table matches a run with no failure.
2. **Trade completeness for freshness.** Set the watermark bound to 1 and run again: more events arrive too late and completeness pages. Set it to 40: nothing is late and freshness pages.
3. **Onboard a team.** Press *Review request*. It is blocked: too much parallelism, a checkpoint interval longer than the recovery target, state with no TTL. Set 4, 60 and 24 and review again to get the Terraform.
4. **Flink or not.** Untick *keeps state across events*, set freshness to 3600: the platform says use the warehouse.

## What is real and what is not

- Real: Flink 1.20 DataStream jobs in an embedded cluster, event-time windows, keyed state, checkpoints, the task failure, the restart and the restore.
- Stand-ins: a replayable in-memory log instead of Kafka, an in-memory upsert table instead of a warehouse. Checkpoints are held in memory, in one process.
- The Terraform targets Amazon Managed Service for Apache Flink. It is validated, never applied.

## A design point worth reading

Flink checkpoints window state but not the watermark. A source that restarts its watermark from the replayed events can accept an event that was already late, and rewrite a finished window with one record. `ReplayableLogSource` checkpoints the highest event time next to the offset and re-emits the watermark before the first replayed record. The tests compare the crashed run with a clean run.

## Run locally

```bash
docker build -t flink-tenant-stream-platform .   # builds and runs the tests
docker run --rm -p 8080:8080 flink-tenant-stream-platform
```

## Technical details

- Java 17, Flink 1.20.1 (`TenantJob.java`: keyBy show, 10 s tumbling windows, side output for late events, fixed-delay restart), JDK HTTP server, one static page, no database.
- The sink is keyed by show and window end, so replayed windows overwrite instead of duplicating.
- API: `GET /health`, `GET /metrics`, `GET /api/tenants`, `POST /api/drill`, `POST /api/onboard`. Drills run one at a time in the background (`202` until done); repeat inputs are served from a cache, and the default drill runs at start-up.
- `terraform/modules/flink-tenant`: managed Flink application, IAM role, log group, alarms on restarts, failed checkpoints and consumer lag.
- CI (`ci.sh`): `terraform fmt` and `validate`, then the image build, which runs the JUnit tests.
