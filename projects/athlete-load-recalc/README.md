# Athlete Load Recalc

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://athlete-load-recalc-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396)](https://dev.java/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A coach opens the squad board and waits, because an old system reads each training form and
works out the load on the spot. This app measures that wait. It then moves the numbers to a
faster place in small steps, while the old screen goes on working.

**Live demo: [athlete-load-recalc-demo.tanglement.dev](https://athlete-load-recalc-demo.tanglement.dev)**

All athletes and training records are invented.

![The squad board with the cost of the old and the new path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/athlete-load-recalc/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Open board, old path**, then **Open board, new path**. The table shows 41 database queries for the old path and 2 for the new one.
2. Press **Move next 5,000 records**. The bar moves on, and forms that could not be read are listed with the reason.
3. Press **Correct a session on the old screen**, then **Check both paths agree**. The edited record is read from its form again, and 0 of 160 athletes differ.
4. Press **Import, calculate in the request**, then **Import, queue the calculation**. Compare the two answer times.
5. Set **Inject a failure** to **one athlete always fails** and import with the queue again. After three attempts one job is counted as failed. Set it to **none** and press **Retry failed jobs**.

## What it does

| Part of the page | What it is for |
|---|---|
| Squad readiness board | Load of the last 7 days against the last 28, with the cost of each path |
| Move session values out of XML | Copies the numbers in batches and checks that both paths agree |
| Match day | Adds a match for a whole squad and recalculates it, at once or through the queue |
| Baselines | Typical and slow times of each operation on this server |

## Why it is built this way

- **A half-moved table still gives the right answer.** The new path uses the copied number where there is one, and reads the form where there is not. A form that cannot be read counts as no load on both paths, so agreement does not prove that the forms are complete.
- **An edit on the old screen does not leave an old number behind.** A database trigger clears the copied number when a form changes. It does not watch the number itself: a wrong value written straight into that column stays until that form changes. The comparison counts the athletes whose last 28 days differ, and repairs nothing.
- **The queue lets the import answer first.** On our run the import took 124 ms with the calculation inside it and 8 ms with the queue. Until the workers finish, the stored result is out of date.
- **A failing job stops after three attempts.** It is then set aside with its error, and a person must press retry. The other athletes are not held up.

![The queue after one job has failed three times](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/athlete-load-recalc/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[REST API]
  A --> R[Readiness: old path and new path]
  A --> M[Batch move]
  A -->|one waiting job per athlete| Q[(PostgreSQL: records, jobs, results)]
  M --> Q
  R --> Q
  W[Two workers] -->|claim a job| Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3.3.5 |
| Data | PostgreSQL through plain JDBC |
| Queue | A PostgreSQL table |
| Page | One static HTML page |
| Tests | JUnit against a real PostgreSQL |

## Run it

Needs JDK 21, Gradle 8 and an empty PostgreSQL database.

```bash
cd projects/athlete-load-recalc
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
gradle test
gradle bootRun
```

Then open http://localhost:8080. Set `PORT` to use another port. Each start drops the app's tables and loads the sample data again.

## Technical details

- **Privacy:** there is no sign-in, and visitors share the data. Do not enter real health data.
- **Load:** session minutes times an effort rating from 0 to 10. The board divides the daily average of 7 days by that of 28 days. This is a demo sum, not medical advice.
- **Queue:** workers claim jobs with `SKIP LOCKED`. A job left by a dead worker is taken up again after 30 seconds. An older result does not replace a newer one.
- **What still costs time:** a queued job reads the athlete's forms the old way. The queue moves that work out of the request and does not make it smaller.
- **Data:** 160 athletes in four squads with 180 days each, which makes 28,800 records.
- **Tests:** they cover the form layouts, agreement of the paths, the trigger, retries, failure, a dead worker and older results.
- **Not included:** sign-in, schema migration tools, metrics export and load tests.
