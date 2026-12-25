# Launch load readiness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-load-readiness-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A connected product can work with a few hundred pilot devices and fail when it sells in the
hundred thousands. This app tests a design against each client's launch fleet, says whether it
is ready, why not, and what to change.

**Live demo: [launch-load-readiness-desk.demo.tanglement.ai](https://launch-load-readiness-desk.demo.tanglement.ai)**

The clients, products and readings are invented.

![A design that fails the launch-day checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-load-readiness-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The three programs read **Not tested**.
2. Press **Run launch-day test**. It reads **Not ready to launch** and all three checks fail: too little capacity, 3 readings counted twice and 1,498 stuck behind unreadable messages.
3. Tick **Skip repeats** and **Park unreadable messages**, then run again. **Keeps up on launch day** still fails.
4. Set **Kafka partitions** to 24, **Java consumers** to 6 and **Rows per database write** to 500, then run again. It reads **Ready to launch**.
5. Read **Summary for the client**, then pick the card "Air purifier fleet" and test its launch.

## What it does

| Part | What it does |
|---|---|
| Program cards | Three client programs with pilot and launch fleet sizes and a status |
| Design | Partitions, consumers, rows per write and two safety switches |
| Run launch-day test | Sends a sample through the log into PostgreSQL and judges three checks |
| Summary for the client | A short text naming each failed check with a set piece of advice |

## Why it is built this way

- **A restart is simulated.** After a partition's first batch is written, the run goes back to the last commit, as a restarted consumer would, so the batch is read again. A partition that stops in its first batch gets no such step.
- **Repeats are refused by a database key.** With **Skip repeats** on, the pair of device and sequence number is unique, so a second copy of a good reading is ignored. With it off, the copies are counted.
- **A bad message can be set aside.** With parking on, a reading whose numbers cannot be parsed goes to a separate table and the rest continue. With parking off, its partition stops there.
- **Capacity is a sizing rule, not a benchmark.** Each write is assumed to take 4 ms plus 0.2 ms per row. The result is no better than that assumption.

![The same design passing after the changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-load-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|design| A[Spring Boot API]
  A --> I[Ingest]
  I --> L[Event log: in memory or Apache Kafka]
  I --> P[(PostgreSQL)]
  A --> R[Readiness: three checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java, Spring Boot, Spring JDBC |
| Data | PostgreSQL, Apache Kafka client |
| Screen | React 18, TypeScript, Vite |
| Tests | JUnit for the checks, the pipeline and the Kafka adapter; Vitest for the client summary |

## Run it

Needs Java 21, Gradle, Node.js and a PostgreSQL server at `127.0.0.1:5432` with a user `app` that needs no password and may create tables in the `postgres` database. For another one, set `DATABASE_URL` with the user in it.

```bash
cd projects/launch-load-readiness-desk
cd web && npm ci && npm test && npm run build -- --outDir ../src/main/resources/static && cd ..
gradle test
gradle bootRun
```

Then open http://localhost:8080 in a browser. The `Dockerfile` builds an image that carries its own database.

## Technical details

- **Sample:** one run sends 3,000 readings from 300 devices, 3 of them unreadable.
- **Capacity check:** estimated rate per consumer, times the consumers that have a partition, must be at least the launch rate, rounded up to a whole number, plus 50%.
- **Limits:** 1 to 48 partitions and consumers, 1 to 500 rows per write.
- **Broker:** without `KAFKA_BOOTSTRAP` an in-memory log is used. With it, Apache Kafka is used, and a test runs that adapter against an embedded broker.
- **State:** results are kept in memory, shared by visitors and lost on restart. Each run empties the three tables first, and runs go one at a time.
- **Routes:** `GET /health`, `GET /api/programs`, `POST /api/programs/{id}/runs` and `POST /api/reset`.
- **Not included:** sign-in, a schema registry, or a real load test.
