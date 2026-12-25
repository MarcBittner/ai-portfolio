# Why is this trend slow?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sensor-trend-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 1.9](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![JDK 21](https://img.shields.io/badge/JDK-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A process engineer opens a chart of plant sensor readings and waits. This app takes three
such complaints and shows where a request spends its time, why it is slow, what fixes it,
and whether the fix meets a response time target.

**Live demo: [sensor-trend-triage-demo.tanglement.dev](https://sensor-trend-triage-demo.tanglement.dev)**

The plant, the complaints and the readings are invented.

![A slow 30-day trend with its load test result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-trend-triage/docs/main.webp)

## Try it

1. Open the page. The "Reactor 2 trend takes forever to open" complaint is selected with **Current code** on. Database pages read is over budget, and the plan shows rows removed by filter.
2. Press **Run load test** with **p95 target (ms)** left at 120. The result shows p50, p95 and p99, and whether the target was met.
3. Press **With the fix**, then **Run load test** again. Pages read fall from about 2,600 to about 220. The chart does not change.
4. Press **Write the team note** for the cause, the fix, the before and after numbers and the check that guards it.
5. Click "Comparing the four pumps is sluggish". About 40,000 rows go to the service to draw 672 points. Press **With the fix** and it drops to 672.

The server is small and shared, so timings vary from run to run.

## What it does

| Part of the page | What it does |
|---|---|
| Complaints | Three complaints, one per slow chart |
| Current code and With the fix | Switches the query, then the load test measures it |
| The chart the user waits for | The trend being drawn |
| Trace of one request | Time for each step, then work counted against a budget |
| Query and PostgreSQL plan | The SQL and its plan |
| Latency targets by use case | Load test results for both versions side by side |
| Team note | A short write-up for the next engineer |

## Why it is built this way

- **The tests check pages read and rows sent, not milliseconds.** Each fixed query must stay within its budget and each slow one must break it. Limit: slower code that leaves both counts alone is not caught.
- **A fixed query has to draw the same chart.** A test compares both results point by point, with a tiny tolerance on the average. Limit: it covers these three queries on the sample data.
- **The three causes differ on purpose.** A missing index, averaging in the service and recomputing history need different fixes. Limit: three cases are examples, not a checklist.
- **The percentile is a measured time.** The load test uses the nearest rank over 12 requests. Limit: with so few, p95 and p99 are both the slowest one.

![The trace, the work budget and the PostgreSQL plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sensor-trend-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Browser page] --> Server[Kotlin HTTP server]
  Server -->|JDBC pool| DB[(PostgreSQL)]
  Server --> Trace[Trace and work counts]
  Server --> Load[Load test]
  Load --> DB
  Seed[seed.sql] --> DB
```

## Stack

| Part | Used |
|---|---|
| Service | Kotlin 1.9 on JDK 21, its HTTP server and JDBC |
| Database | PostgreSQL 16 |
| Page | One HTML page with inline script, chart drawn as SVG |
| Tests | `kotlin.test` on JUnit, against a real PostgreSQL |

## Run it

You need JDK 21, Gradle and Docker for the database. From this folder:

```sh
docker run -d -p 127.0.0.1:5432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16
export DATABASE_URL=postgres://postgres@localhost:5432/postgres
gradle test
gradle run
```

Then open http://localhost:8080. The tests or the first start load the sample data.

## Technical details

- **Data:** 691,200 readings, from eight signals, one a minute, for 60 days.
- **Trace:** timed inside the service. The plans come from `EXPLAIN (ANALYZE, BUFFERS)`.
- **Two versions:** both queries exist side by side, on separate tables where an index differs.
- **Load test:** 12 requests, 2 at a time, one test at a time. It runs inside the service, so network time is left out.
- **Tests:** same chart before and after, work budgets, percentiles, plan reading, JSON escaping and the HTTP API.
- **Not included:** sign-in and writing new readings.
