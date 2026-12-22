# city-feed-quality-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://city-feed-quality-desk-demo.tanglement.dev

![zone board and agency feeds](docs/screenshot.png)

A city operations team has to decide where to send a water crew, using data from agencies that do not send it the same way. This demo joins pressure sensors, 311 calls and public works orders into one board per neighbourhood, and holds back anything it cannot trust. The city, people and figures are invented.

## Try it

1. Press **Reset data**, then **Receive next hour**. **Harbour East** turns to **Send a crew**: two sensors are low, people are calling, and no work order is open. Five bad rows appear under **Quarantined rows**, each with its reason.
2. Press **Receive next hour** again. The sensor vendor has renamed a column, so the batch is held. **Westfield** reads only **Watch**, and its pressure is marked **(old)**.
3. Press **Approve column mapping (kPa to psi)**. The held readings are converted and loaded, and **Westfield** turns to **Send a crew**.
4. Under **Caller records**, pick Zone **Westfield** and press **Show calls**: names and phones are masked. Set Role to **Utility supervisor** and press **Show calls** again. **Access log** records both views.
5. Press **Show lineage** and open **zone_status** to follow the board back to the raw feeds.

The first visit after a quiet spell can take a minute to load.

## Why it is built this way

- A batch with unexpected columns is held whole. Loading what still matches would leave the board half right with no sign of it.
- Bad rows go to a quarantine table with a reason, so the agency can be told what to fix.
- The board changes only when every dbt test passes. Otherwise it keeps the last good version and says which test failed.
- Lineage is read from the file dbt writes on each build, so it cannot drift from the SQL.

## Technical details

- Python 3.11, FastAPI (`/docs`), dbt Core with DuckDB. One HTML page with no build step.
- Layers: raw `bronze` tables, `checked_*` and `stg_*` models, then `zone_status` and `quarantine`. Each delivery runs `dbt build`.
- Tests: pytest drives the real dbt build through the API: quarantine, held batch and replay, masking, lineage, and a failing data test that leaves the board unchanged.
- Not included: Spark, Kafka, Databricks, live agency connections, sign-in. The role list is there to show the masking, not to secure it.
- Data is in one shared database and resets on restart.

```sh
docker build -t city-feed-quality-desk . && docker run -p 8080:8080 city-feed-quality-desk
```
