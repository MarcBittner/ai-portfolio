# flink-tenant-stream-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flink-tenant-platform-demo.tanglement.dev

![failure drill result with service levels](docs/screenshot.png)

Several teams want live numbers from the same stream of bids and orders, and none wants to run its own streaming system. This demo is a small shared platform: it runs a team's job, breaks it on purpose, shows that the answer is still right, and checks a new team's request before it is let in. The events are invented.

## Try it
1. Press **Run failure drill**. A task fails part way, is restored from a checkpoint, and the page reports the same result as a run with no failure.
2. Set **Watermark bound (s)** to `1` and run again: completeness shows **PAGE**. Set it to `40`: freshness shows **PAGE**.
3. Under **2. Onboard a team**, press **Review request**. It is **blocked** for too much parallelism, a slow checkpoint interval and state with no expiry.
4. Set **Parallelism** to `4`, **Checkpoint (s)** to `60` and **State TTL (h)** to `24`, then press **Review request**. It is approved and shows the Terraform.
5. Untick **keeps state across events**, set **Freshness target (s)** to `3600` and review again. The verdict is **not Flink**: use the warehouse.

## Why it is built this way
- Real Flink jobs run inside one process, so checkpoints, the failure and the restore are real and the demo still fits in one container.
- Flink saves window state but not the watermark. The source saves the highest event time with its offset, so a replay cannot rewrite a finished window.
- Results are written by show and window end, so replayed windows overwrite instead of adding rows.

## Technical details
- Java 17, Apache Flink 1.20, the JDK HTTP server, one static page, no database.
- `TenantJob.java` (windows, late events, restart), `ReplayableLogSource.java`, `Onboarding.java` (request checks and Terraform).
- `terraform/modules/flink-tenant` describes a managed Flink application with its role, logs and alarms. It is validated, never applied.
- Tests (JUnit) run during the image build and compare a crashed run with a clean one.
- Not included: Kafka (a replayable in-memory log stands in), durable checkpoint storage, a real warehouse.

```sh
docker build -t flink-tenant-stream-platform . && docker run -p 8080:8080 flink-tenant-stream-platform
```
