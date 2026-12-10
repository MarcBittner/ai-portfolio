# rails-query-plan-gate

![a pull request blocked for running 51 queries, with the query plan](docs/screenshot.png)

A CI check that blocks a Rails pull request when its database queries are too expensive, and attaches the query plan so the author can see why.

It runs the ActiveRecord code from the pull request against a real PostgreSQL with a realistic amount of data (a fleet maintenance app: 2,000 vehicles, 200,000 fuel entries), counts what the code did, and compares it with a budget.

**Live:** https://rails-query-plan-gate.demo.tanglement.ai · all data is invented.

## Try this (about three minutes)

1. **#412, last service date.** Loaded when the page opens. One innocent line runs 51 queries. Read the plan, then press "Apply the suggested fix and re-run".
2. **#418, filter by station.** A new filter with no index reads all 200,000 rows. The fix adds the index inside a transaction, measures again and rolls it back.
3. **#427, open issue count.** Only one query, so a query counter would miss it. The gate also counts the Ruby objects built.
4. **#436, VIN lookup.** A healthy change. It passes.
5. **Ask the model to explain it.** A small model writes the note to the author. If it states a number the gate did not measure, its text is thrown away.
6. **Run the check now.** All six pull requests against their expected results.

## What fails a pull request

| Check | Budget | Catches |
|---|---|---|
| Queries per request | 5 | N+1 loops |
| Ruby objects loaded | 500 | filtering or counting in Ruby |
| Rows the database read | 5,000 | deep `OFFSET`, weak indexes |
| Largest full table scan | 10,000 rows | a missing index, or a function that hides one |

Query time is shown but never fails a build, because it changes from one CI runner to the next. Rows read and query counts do not.

## Run it

```bash
cd projects/rails-query-plan-gate
docker build -t query-gate .
docker run --rm -p 8080:8080 query-gate                 # the web page
docker run --rm query-gate ruby bin/gate fuel-vendor    # the CI check: prints the comment, exits 1
docker run --rm query-gate ruby test/gate_test.rb       # tests
```

In a CI job, the step is the second command. A non-zero exit blocks the merge and the printed Markdown is the review comment.

## Technical details

- Ruby 3.3, ActiveRecord 7.2, PostgreSQL 17, one container. The web server is WEBrick; there is no full Rails app around the models.
- Statements and object counts come from the `sql.active_record` and `instantiation.active_record` notifications. Each captured `SELECT` is run again under `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`; rows read is returned rows plus rows removed by filters, times loops, over every table scan node.
- Parallel workers, JIT and autovacuum are off so a plan is the same every run.
- Every run happens in a transaction that is rolled back, including the sample migration.
- The sample code is fixed in `lib/changes.rb`, and what the page shows is the string that runs. The web app never evaluates visitor input.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). It has no say in pass or fail. Without it the page uses built-in wording and says so.
- Limits: six hand-written samples, not a measured accuracy figure; only `SELECT` statements are explained; a real setup needs seed data sized like production.
