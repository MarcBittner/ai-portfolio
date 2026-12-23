# practice-customer-360

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://practice-customer-360-demo.tanglement.dev

![customer view with two identity matches waiting for a decision](docs/screenshot.png)

A company that sells software to dental practices keeps each customer in several systems: sales, subscriptions, payments, accounting, calls, support and the product itself. Nobody can answer "what is happening with this practice?", and finance and operating reports disagree. This demo joins those records into one view per practice and refuses to publish it until the numbers tie out. All data is invented.

## Try it

1. Read the red banner: **Not published**, with $25,176 of billing revenue that belongs to no practice.
2. Under **Needs a decision**, press **Same practice** on both rows. The banner turns green and **Gap** shows $0.
3. Under **Practices**, press **Northfield Orthodontics**. You see its contract, billing, payments, usage, support and calls, and the rule that joined each source record to it.
4. Under **Nightly load**, set **What arrives tonight** to **New Stripe connector sends cents** and press **Run load**. The load is held back, the figures stay on the last good load, and recovery steps appear.
5. Press **Run recovery**. The banner turns green again. **Start over** brings the two undecided matches back.

## Why it is built this way

- A record is joined by id, then email domain, then name and postcode. A similar name alone is only suggested, because a wrong merge puts one customer's debt on another.
- Annual recurring revenue (ARR) comes from billing only. The amount typed into the sales system is shown next to it, with the likely reason for each difference.
- A failed test stops publishing and keeps the last good figures. A stale source only warns, so one quiet connector does not freeze every report.
- The app and `dbt build` run the same SQL model and test files, so what the screen reports is what CI checks.

## Technical details

- SQL models in dbt layout (staging, identity, marts) with singular tests and column definitions in `schema.yml`. Python 3, FastAPI, one plain HTML page.
- The app runs the model files in an in-memory DuckDB, resolving `ref()` and `source()` itself. CI also runs real `dbt build` with dbt-duckdb and compares the test results.
- The server keeps no state. Your decisions live in the page, so visitors do not affect each other.
- Tests cover identity matching, the ARR tie-out, each faulty load, the stale source warning and agreement with dbt.
- Not included: Snowflake itself (DuckDB stands in), real connectors, scheduling, sign-in, access roles, warehouse cost reporting.

```sh
docker build -t practice-customer-360 . && docker run -p 8080:8080 practice-customer-360
```
