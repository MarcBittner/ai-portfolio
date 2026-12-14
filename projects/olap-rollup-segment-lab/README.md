# olap-rollup-segment-lab

Observability data is mostly the same few questions asked of a huge volume of events: how many errors, how slow, which service, in the last hour. Storing every raw event makes those questions slow and expensive. This service shows the idea behind an OLAP database built for that workload: summarise events at ingest (rollup), store them in time-partitioned segments, and answer queries by reading only the segments and rows that matter.

**Live:** https://olap-rollup-segment-lab.demo.tanglement.ai (30,000 synthetic log events from eight made-up services; nothing real).

## Try this (about three minutes)

1. Press **1. Default rollup**: minute buckets by service and level. 30,000 events collapse to a fraction of that in stored rows, and the page confirms hourly count, latency sum and latency max equal a brute-force scan of the raw events.
2. Press **2. Coarse rollup**: hour buckets, service only. Storage drops again; the cost is detail.
3. Press **3. Slowest services on errors** (topN with a filter) and **4. One hour only** (timeseries over one hour): the stats show how many of the six segments were pruned by time.
4. Press **5. Ask for a dropped field**: region was not ingested, so the query is rejected with the reason. Press **6. Rich rollup** to ingest region too, then ask again.

## Why this fits a backend role on an observability database

The role is Java microservices and database internals for a store that ingests observability and security data and answers queries fast and cheaply. The same trade-offs appear here in plain Java: a rollup spec (granularity, dimensions, aggregators), hourly segments, segment pruning by interval, native timeseries, topN and groupBy queries, and an exactness check that rolled-up answers match the raw data. Streaming sources such as Kafka or Flink would feed `Store.ingest`; this demo replays a fixed batch so results are repeatable.

## Technical details

- Java 21, Spring Boot 3.3, Gradle, Jackson. Tests: `gradle test` (JUnit 5, MockMvc).
- `Store.java`: rollup (`bucket + dimension values` key with count, latency sum/max, bytes sum), hourly segments, interval pruning, query planner, `verify()` against the raw events.
- `GET /api/datasource`, `POST /api/ingest`, `POST /api/query`, `GET /health`. Everything is in memory and rebuilt on start.
- Container: `Dockerfile`, port from `$PORT`, 512 MB.
