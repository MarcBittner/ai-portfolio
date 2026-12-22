# warehouse-publish-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://warehouse-publish-gate-demo.tanglement.dev

![ingestion freshness and published campaign numbers](docs/screenshot.png)

A company that runs creator campaigns keeps posts and orders in one database and makes decisions from a separate warehouse. If a bad row or a renamed column slips across, brands see wrong revenue and AI tools repeat it. This demo moves the changes across, tests them, and keeps the last good numbers on screen when a test fails. All data is invented.

The first load after a quiet spell can take about a minute.

## Try it

1. Press **Reset sample data**, then **Run an hour of activity**. Under *Ingestion and freshness*, `posts` and `orders` turn **late**.
2. Press **Sync changes**, then **Build and publish**. Both tables turn **current** and the banner says **Version 2: all 15 tests passed**.
3. Press **Add bad orders**, **Sync changes**, **Build and publish**. The banner says **Publish blocked: 3 of 15 tests failed** and shows the two bad rows. The campaign numbers stay as they were. Press **Quarantine failing rows**, then **Build and publish**: version 3 is published.
4. Press **Rename a source column**, **Run an hour of activity**, **Sync changes**. `orders` is **held** with the reason, while `posts` still loads. Press **Map the new column**, then **Sync changes**: `orders` catches up.
5. Under *Who may read it*, choose **AI agent** and `raw.orders`, then **Run query**: it is denied. Choose `creator_performance` and run again: email and payout are masked.

Section 4 compares a managed connector with your own, table by table, from prices and volumes you type in.

## Why it is built this way

- **Publish only after the tests pass.** Models build to the side and replace the published tables in one transaction. Readers never see a half-built or failing version.
- **The connector stops on a shape change.** A renamed column holds that one table instead of loading empty values. Other tables keep flowing.
- **Merges are keyed on row id and log position.** A batch delivered twice changes nothing, so retries are safe.
- **The app runs the dbt files with a small runner of its own.** This keeps it small enough for a modest server. A test runs real `dbt build` on the same warehouse and fails if the two disagree.

## Technical details

**Stack.** Python 3.11, FastAPI, DuckDB, a dbt project (`dbt/`), and one HTML page with no build step.

**How it fits together.** SQLite stands in for the operational Postgres database; triggers write every insert, update and delete to a change log. `connector.py` checks each batch against the expected columns and merges it into `raw`. `models.py` builds staging and mart tables and runs the column tests from `schema.yml`. `platform.py` publishes, tracks freshness, derives lineage from the models' `ref()` calls and applies the read policy. State lives in memory, is shared by all visitors, and resets on restart.

**Tests.** Sync matches the source after updates and deletes; replayed and stale batches change nothing; bad rows block publishing; a renamed column holds only its table; role masking; the cost comparison; the HTTP routes; dbt and the app's runner agree.

**Not included.** No real AWS, BigQuery or Fivetran connection: DuckDB stands in for the warehouse, so the SQL is not checked against BigQuery. No orchestrator or scheduler; each step is a button. Lineage is per model, not per column. The role picker shows the policy and is not authentication. Cost defaults are placeholders, not vendor prices.

Run it:

```bash
docker build -t pubgate . && docker run --rm -p 127.0.0.1:8080:8080 pubgate
```
