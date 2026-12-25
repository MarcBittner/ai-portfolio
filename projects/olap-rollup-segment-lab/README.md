# Faster log questions by summing events early

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://olap-rollup-segment-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)

A team that runs online services asks the same things of its logs: how many errors, how
slow, which service. This app adds log events into summary rows as they are loaded, and
shows what that saves and which questions you can then no longer ask.

**Live demo: [olap-rollup-segment-lab.demo.tanglement.ai](https://olap-rollup-segment-lab.demo.tanglement.ai)**

The services and log events are invented.

![The rollup report and a table of the slowest services on errors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/olap-rollup-segment-lab/docs/main.webp)

## Try it

Visitors share one store, so start with step 1.

1. Press **1. Default rollup**. The report shows 30,000 events held as 6,148 stored rows, a 4.88x rollup, marked "exact".
2. Press **3. Slowest services on errors**, then **4. One hour only**. The second result scans 1 of 6 segments.
3. Press **2. Coarse rollup**. The events now fit in 48 rows, and the report reads 625x.
4. Press **5. Ask for a dropped field**. The query is rejected because region was not kept.
5. Press **6. Rich rollup**, which keeps region, then **5. Ask for a dropped field** again. A table of regions appears.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Rollup buttons | Load the events again with a preset time bucket and list of fields |
| Query buttons | Run a preset question |
| Ingest spec | Lets you edit the rollup as JSON, then press Ingest |
| Query | Lets you edit a question as JSON, then press Run query |
| Rollup report | Stored rows, rollup ratio, estimated size and the exactness mark |
| Results | A table with segments and rows scanned, "No rows", or a rejection |

A rollup keeps any of `service`, `level` and `region`, in buckets of `SECOND`, `MINUTE`,
`FIVE_MINUTE` or `HOUR`. Questions are of type `timeseries`, `topN` or `groupBy`.

## Why it is built this way

- **Events are summed when they are loaded.** Events that share a time bucket and the kept field values become one row with a count, latency sum, latency maximum and byte sum. The limit: percentiles are not available, and the raw events stay in memory too, so the size figure is an estimate of the idea.
- **Whole hours outside the time range are skipped.** Rows are filed in one-hour segments, and a query passes over segments that end by its `from` or start at or after its `to`. The limit: the range is matched against each row's bucket start, so with hour buckets a half-hour edge is not exact.
- **The report checks the rollup against the raw events.** For each hour it compares count, latency sum and latency maximum with a scan of the raw events. The limit: byte sums and the split by field are not compared.

![A question about a field the rollup dropped, rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/olap-rollup-segment-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|rollup spec or query| A[Spring Boot API]
  E[Raw events in memory] --> I[Rollup]
  A --> I --> S[(Hourly segments)]
  A --> Q[Query planner] --> S
  S --> V[Exactness check]
  E --> V
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Server | Spring Boot 3.3 |
| Page | One HTML file with its script inline |
| Data | In memory, no database |
| Tests and build | JUnit, Spring MockMvc, Gradle, Docker |

## Run it

Needs JDK 21 and Gradle (there is no wrapper).

```bash
cd projects/olap-rollup-segment-lab
gradle test bootJar
java -jar build/libs/app.jar   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. Whoever can reach the app can reload the store, which changes what other visitors see.
- **Data:** 30,000 events from eight services over six hours, generated at start from a fixed seed.
- **Size estimate:** 36 bytes for each raw event, against 40 bytes plus 4 per kept field for each stored row. With second buckets and all three fields it comes out larger than raw.
- **Result length:** `topN` and `groupBy` are capped at 10 rows unless `threshold` sets another cap. The page shows the first 40 rows of a result.
- **API:** `GET /api/datasource`, `POST /api/ingest`, `POST /api/query` and `GET /health`.
- **Not included:** streaming input, saving to disk, or a real database engine.
