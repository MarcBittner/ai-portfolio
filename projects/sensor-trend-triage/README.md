# sensor-trend-triage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sensor-trend-triage-demo.tanglement.dev

![slow trend triage screen](docs/screenshot.png)

A process engineer opens a chart of plant sensor readings and waits. This demo takes three such complaints and shows where each request spends its time, why it is slow, what fixes it, and whether the fix meets a response time target. The plant, the complaints and the readings are invented.

## Try it

1. Open the page. **Reactor 2 trend takes forever to open** is already selected, with **Current code** on. In **Work done for one request**, **Database pages read** is marked over budget, and the plan shows **Rows Removed by Filter**.
2. Press **Run load test**. The result reads **Target missed**, with p50, p95 and p99.
3. Press **With the fix**, then **Run load test** again. Pages read fall from about 2,600 to about 220 and the result should read **Target met**. The chart does not change.
4. Press **Comparing the four pumps is sluggish**. **Rows sent to the service** is about 40,000 to draw 672 points. Press **With the fix** and it drops to 672.
5. Press **Write the team note** for the cause, the fix, the before and after numbers and the check that stops it coming back.

The server is small and shared, so a slow query can take several seconds and timings vary from run to run.

## Why it is built this way

- CI checks pages read and rows sent, not milliseconds. Those counts stay the same on a laptop, a busy CI runner and a slow server, so the check does not fail at random.
- A test compares every fixed query with the slow one, point by point. A fast chart that shows different numbers is not a fix.
- The three causes differ on purpose: a missing index, averaging in the service instead of the database, and recomputing history. One habit would not catch all three.
- The load test uses the nearest rank percentile, so every p95 is a time that one request really took.

## Technical details

- Kotlin 1.9 on Java 21, using the JDK's HTTP server and JDBC. No framework.
- PostgreSQL 16. 691,200 readings: eight signals, one a minute, for 60 days.
- The trace is timed inside the service around the connection wait, the query, row mapping, downsampling and JSON. Plans are real `EXPLAIN (ANALYZE, BUFFERS)` output.
- Both versions of each query exist side by side, on separate tables where an index differs, so one visitor cannot change what another sees.
- Tests (`gradle test`, needs `DATABASE_URL`): same chart before and after, work budgets, percentiles, plan reading, JSON escaping and the HTTP API.
- Not included: sign-in, writing new readings, and load over the network. The load test calls the same code path from inside the service, 12 requests, 2 at a time, one test at a time.

```sh
docker build -t sensor-trend-triage . && docker run -p 8080:8080 sensor-trend-triage
```
