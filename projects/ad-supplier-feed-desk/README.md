# ad-supplier-feed-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ad-supplier-feed-desk-demo.tanglement.dev

![the morning's supplier deliveries, with three held and one late](docs/screenshot.png)

A media agency gets a data file from each advertising supplier every morning. If one is wrong and gets loaded, the client report is wrong. This desk checks every delivery, loads only the good ones into the warehouse, and says exactly what is wrong with the rest. All suppliers, clients and figures are invented.

## Try it

1. Press **Reset the morning**. The line at the top reads **2 loaded, 3 held, 1 late**, and **Paid social** is open: its spend is about 90 times a usual day.
2. Press **Draft note to supplier** to get the message describing the fault. Nothing is sent.
3. Press **Apply fix and rerun: Read spend as cents and divide by 100**. The feed turns **Loaded** and client totals go up. Press **Rerun the load**: the row count stays at 18, so nothing is counted twice.
4. Select **Programmatic display**, then **Retail media**, and press each **Apply fix and rerun** button. Then select **Connected TV** and press **Receive the late file**. All 6 feeds are loaded.
5. Press **Runbook** to see the feed agreements, the checks and the warehouse SQL.

## Why it is built this way

- A held file loads nothing. A half-loaded day is harder to spot and repair than a missing one.
- The load is a `MERGE` on day, supplier, client, campaign and placement, so a rerun after a failure is safe.
- A fix is a named rule that a person approves, and the file then has to pass every check again.
- The runbook is built from the same definitions the pipeline runs, so it cannot drift from them.

## Technical details

- Python 3.11, FastAPI (`/docs`), one plain HTML and JavaScript page.
- Warehouse SQL is written in the BigQuery dialect (`src/feeddesk/sql`) and translated by sqlglot to run on DuckDB in memory. It has not been run against BigQuery itself, and the translation drops the partition and cluster clauses.
- Flow: CSV file, column check, raw table of text, staging SQL that casts and cleans, check queries that return the offending rows, then the merge.
- Tests: pytest covers each fault and its fix, rerun safety, the late file, refused actions and parsing of the SQL.
- State lives in memory, is shared by visitors and resets on restart.
- Not included: sign-in, a real scheduler, real supplier connections.

```sh
docker build -t ad-supplier-feed-desk . && docker run -p 8080:8080 ad-supplier-feed-desk
```
