# athlete-load-recalc

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://athlete-load-recalc-demo.tanglement.dev

![squad readiness board with the old and new path costs](docs/screenshot.png)

A coach opens the squad board and waits, because an old system reads every training form ever filed and works out each athlete's load on the spot. This demo measures that wait, then fixes it in steps that keep the old screens running: move values out of XML in batches, and hand heavy calculations to a background queue. The athletes and records are invented.

## Try it

The free server sleeps when idle, so the first visit can take a minute or two.

1. Press **Open board, old path**, then **Open board, new path**. The table shows server time, database queries, rows read and XML forms parsed for each, and a line says both give the same ratios.
2. Press **Move next 5,000 records**. The bar advances and unreadable forms are listed with the reason.
3. Press **Correct a session on the old screen**, then **Check both paths agree**. The edited record goes back to being read from XML, and the comparison reports 0 athletes that differ.
4. Press **Import, calculate in the request**, then **Import, queue the calculation**. Compare the two answer times and watch the queue counts drain.
5. Set **Inject a failure** to *one athlete always fails* and press **Import, queue the calculation**. After three attempts one job is counted under **Failed**. Set it to *none* and press **Retry failed jobs**.

## Why it is built this way

- The XML stays. A typed column is added beside it and filled in batches, so there is no cut-over day and a half-moved table gives correct answers.
- A database trigger sends a record back to XML when something changes the form without knowing about the new column. Old code cannot leave a stale number behind.
- The queue is a PostgreSQL table claimed with `SKIP LOCKED`. It adds no new service, allows one waiting job per athlete, and reclaims jobs from a worker that died.
- Each job recalculates from the records and will not overwrite a result made from newer data, so running it twice is safe.

## Technical details

- Java 21, Spring Boot 3.3 REST API, plain JDBC, PostgreSQL 16. The page is one static HTML file.
- Load is session minutes times effort rating (0 to 10). The ratio is the daily average of the last 7 days over the last 28.
- The old path is one query per athlete over their full 180 days. The new path is one query over 28 days with the `(athlete_id, recorded_on)` index. The comparison in step 3 checks results, not speed.
- The new path still parses XML for rows not yet moved.
- Tests run against a real PostgreSQL: form layouts, path parity half and fully moved, the trigger, retry, failure, reclaim and stale-result rules.
- One Docker image starts its own PostgreSQL, or uses `DATABASE_URL`. Visitors share the data, and a restart resets it.
- Not included: sign-in, schema migration tooling, metrics export, load testing.

```sh
docker build -t athlete-load-recalc . && docker run -p 8080:8080 athlete-load-recalc
```
