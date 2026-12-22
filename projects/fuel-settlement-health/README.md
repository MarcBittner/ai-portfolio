# fuel-settlement-health

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fuel-settlement-health-demo.tanglement.dev

![health screen with three failing checks and the slow query plan](docs/screenshot.png)

A company that lets truck drivers pay for fuel has to show carriers their purchases quickly and charge each purchase exactly once. This demo shows three ways a Rails app gets that wrong, measures each one, and lets you fix two of them. All carriers, truck stops and amounts are invented.

## Try it

1. Press **Reset demo data** and wait for the button to come back. Three checks read **FAIL**.
2. Under *1. Carrier statement is slow*, read the plan (a `Seq Scan` over 200,000 rows), then press **Add the index**. The plan changes to an `Index Scan` and the first check reads **PASS**.
3. Under *2.*, press **Settle 20 with the old job**. After a few seconds the line reads that 5 purchases were charged twice, with the dollar amount.
4. Press **Settle 20 with the idempotent job**. The same timeouts happen and Sidekiq retries, but the line reads **0 charged twice** and the second check passes.
5. Read *3. Failures that keep coming back*. Both jobs' timeouts are listed with how often each failed and why.

## Why it is built this way

- The plan comes from `EXPLAIN (ANALYZE, BUFFERS)` run on each request, so the numbers are measured. The check uses pages read, not time, because time changes from machine to machine.
- The index is created `CONCURRENTLY`, so on a live table it would not block writes.
- The fixed job writes the ledger row under a unique key and changes the balance only if that row was new, in one transaction. The card network call sits outside the transaction, so no row lock is held while waiting.
- Failures are grouped by job, error class and message with numbers removed, so one cause is one line and not hundreds.

## Technical details

- Ruby 3.3, Rails 8.1, PostgreSQL 17, Sidekiq 7 on Redis. One page, a few JSON routes.
- The retries are real Sidekiq retries. Sidekiq runs inside the web process so everything fits one small container.
- The card network is a stand-in that loses the reply for every fourth purchase on the first try.
- The errors listed for the payout and receipt jobs are sample history. Those jobs are not implemented.
- Tests run against a real PostgreSQL: both jobs under a retry, the query before and after the index, and the page.
- Not included: sign-in, multiple companies, Rails migrations (the schema is plain SQL in `lib/schema.rb`).
- Data is rebuilt on every start and visitors share it.

```sh
docker build -t fuel-settlement-health . && docker run -p 8080:8080 fuel-settlement-health
```
