# Burst-safe order write path

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://burst-order-write-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring WebFlux](https://img.shields.io/badge/Spring-WebFlux-6DB33F?logo=spring&logoColor=white)](https://docs.spring.io/spring-framework/reference/web/webflux.html)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

Orders arrive in a rush, clients retry, and the process that writes to long-term storage sometimes
dies halfway. This app runs that burst and shows whether every order is stored exactly once.

**Live demo: [burst-order-write-path-demo.tanglement.dev](https://burst-order-write-path-demo.tanglement.dev)**

All orders are made up.

## Try it

1. Press **Start the guided tour**, or go on by hand.
2. Press **Send order** twice. The second answer says nothing new was queued.
3. Press **Run the burst**. Every order is stored once although the writer dies along the way.
4. Untick **Write by order id** and run again. Rows delivered a second time are counted twice.
5. Put your own traffic in section 3. You get a pod range, the time to empty the queue, a Kubernetes file and a K6 load test.

## Why it is built this way

- **The key is reserved and the order queued in one Redis script.** A pod that dies cannot leave a
  reserved key with nothing queued, which would turn the client's retry into a lost order.
- **The writer confirms only after the write.** A death in between means delivery again, never loss.
  The store then has to merge by order id.
- **The same settings crash the same batches**, so two runs can be compared.

## Limits

- The queue is a Redis stream standing in for SQS, Kafka or Kinesis.
- The long-term store is a table in memory that behaves like a warehouse MERGE. It is not Databricks.
- A burst run takes all requests in first and then drains the queue, with one writer. Its times are
  those of one small shared server.
- The pod and queue figures in section 3 are arithmetic on your inputs, not a measurement. The
  Kubernetes file and K6 script are starting points that have not been run on a cluster.
- No API gateway, sign-in or rate limit is included.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[WebFlux endpoints]
  A -->|reserve key and queue, one script| R[(Redis stream)]
  R --> W[Batch writer]
  W -->|write, then confirm| S[(Long-term store)]
  A --> Z[Sizing: pods, YAML, K6]
```

## Run it

You need Java 21, Gradle 8.10 and a Redis on port 6379. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080.

## Technical details

- **Endpoints.** `GET /health`, `POST /api/orders` (with `Idempotency-Key`: 202 new, 200 repeat,
  422 same key for another order), `POST /api/runs` and `POST /api/size`.
- **Stack.** Java 21, Spring Boot 3.3 WebFlux, Project Reactor, reactive Redis, one static page.
