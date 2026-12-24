# repayment-run-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://repayment-run-desk-demo.tanglement.dev

![payday repayment run with six members](docs/screenshot.png)

A money app lends members small cash advances and collects them on payday. Pulling the money at the wrong moment can overdraw a member, and pulling it twice is worse. Both end up as support tickets. This page runs one day of collections, shows what happened to each member, and answers "why was I charged, or not?". All members, balances and transactions are invented.

## Try it

1. On **Today's run**, press **Run collections**. Two members are **Paid**, two are **Moved to next payday**, one is **Needs a person** and M-3004 shows **Bank did not answer**. The bank has received 4 debits.
2. Press **Run collections** again. The count stays at 4: nothing is sent twice.
3. On M-3004, press **Check with bank**. The bank had taken the money, so the row changes to **Paid** without a new debit.
4. Click **M-3002** to see the plain answer and the history for a member whose balance was too low.
5. Press **Query speed**, then **Measure the query**, to compare the same lookup with and without its index. **Reset data** starts over.

## Why it is built this way

- The debit is written to the database before the bank is called, under a unique key, so overlapping runs or a restart cannot send it again.
- No answer from the bank is its own state. The app asks what happened instead of guessing that it failed.
- The balance is checked first and a $20 cushion must remain. After two returned debits the app stops and hands the member to a person.
- The history lookup has an index that holds every column it returns, so PostgreSQL reads 20 rows instead of the whole table.

## Technical details

- Java 21, Spring Boot REST API, PostgreSQL 16 through JDBC with Flyway migrations.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- The bank is a stand-in behind a three-method interface.
- Query timings are measured live with `EXPLAIN ANALYZE` on 100,000 rows. The run without the index switches index scans off for that one transaction. Times vary with the server.
- Tests: JUnit for the debit rule, and for the API against a real PostgreSQL, including four runs at once. Vitest for the formatting.
- Not included: sign-in, a real bank connection, a scheduler, moving money.

```sh
docker build -t repayment-run-desk . && docker run -p 8080:8080 repayment-run-desk
```
