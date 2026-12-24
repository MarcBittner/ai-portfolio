# Why is this trend slow?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sensor-trend-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Java 21](https://img.shields.io/badge/Java-21-orange?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A process engineer opens a chart of plant sensor readings and waits. This app takes three
such complaints and shows where each request spends its time, why it is slow, what fixes it,
and whether the fix meets a response time target.

**Live demo: [sensor-trend-triage-demo.tanglement.dev](https://sensor-trend-triage-demo.tanglement.dev)**

The plant, the complaints and the readings are invented.

![A slow 30-day trend with its load test result, target missed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-trend-triage/docs/screenshot.png)

## Try it

1. Open the page. **Reactor 2 trend takes forever to open** is selected, with **Current code** on. Under **Work done for one request**, **Database pages read** is over budget, and the plan shows **Rows Removed by Filter**.
2. Press **Run load test**. With the **p95 target (ms)** left at 120, the result reads **Target missed**, with p50, p95 and p99.
3. Press **With the fix**, then **Run load test** again. Pages read fall from about 2,600 to about 220 and the result reads **Target met**. The chart does not change.
4. Press **Write the team note** for the cause, the fix, the before and after numbers and the check that stops it coming back.
5. Press **Comparing the four pumps is sluggish**. **Rows sent to the service** is about 40,000 to draw 672 points. Press **With the fix** and it drops to 672.

The server is small and shared, so timings vary from run to run. If a result lands close to the target, run it again.

## Screens

The app is one page. These are its parts.

| Part | What it does |
|---|---|
| Complaints | Three customer complaints, one per slow chart |
| Controls | Switch between the current code and the fix, set the target, run the load test |
| Chart | The trend the user is waiting for |
| Trace of one request | Time for the connection wait, the query, row mapping, downsampling and JSON, then the work counts against budget |
| Query and PostgreSQL plan | The SQL and its plan, with the costly lines marked |
| Latency targets by use case | Load test results for both versions, side by side |
| Team note | A short write-up to hand to the next engineer |

## Why it is built this way

- **CI checks pages read and rows sent, not milliseconds.** The tests run each query and compare its counts with a budget per use case. This does not catch a slowdown that leaves both counts alone, such as slower code in the service.
- **A fixed query has to draw the same chart.** A test compares the fixed and slow results point by point, with a small tolerance on the average. It covers the three queries shown here, on the sample data.
- **The three causes differ on purpose.** A missing index, averaging in the service instead of the database, and recomputing history need different fixes. Three cases are examples, not a full checklist.
- **The percentile is a measured time.** The load test uses the nearest rank. With only 12 requests, p95 and p99 are both the slowest one.

![The trace, the work budget and the PostgreSQL plan for the slow query](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-trend-triage/docs/plan.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> H[Kotlin HTTP server]
  H -->|JDBC, pool of 4| D[(PostgreSQL)]
  H --> T[Trace and work counts]
  H --> L[Load test, 2 at a time]
  L --> D
  D -->|EXPLAIN ANALYZE, BUFFERS| H
  S[seed.sql] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Service | Kotlin 1.9 on Java 21, with the JDK HTTP server and JDBC |
| Database | PostgreSQL 16 |
| Page | Plain HTML, CSS and JavaScript, chart drawn as SVG |
| Tests | kotlin.test on JUnit 5, against a real PostgreSQL |

## Run it

Needs Docker. The image holds the service, PostgreSQL and the sample data.

```bash
docker build -t sensor-trend-triage .
docker run -p 8080:8080 sensor-trend-triage
```

Then open `http://localhost:8080`. The tests need Java 21, Gradle and an empty PostgreSQL database in `DATABASE_URL`, then `gradle test`.

## Technical details

- **Data:** 691,200 readings: eight signals, one a minute, for 60 days.
- **Trace:** timed inside the service. Plans are real `EXPLAIN (ANALYZE, BUFFERS)` output.
- **Two versions:** both queries exist side by side, on separate tables where an index differs, so switching versions does not change the database.
- **Load test:** 12 requests, 2 at a time, one test at a time. It calls the same code path from inside the service, so network time is not included.
- **Tests:** same chart before and after, work budgets, percentiles, plan reading, JSON escaping and the HTTP API.
- **Not included:** sign-in and writing new readings.
