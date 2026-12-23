# creator-earnings-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://creator-earnings-pipeline-demo.tanglement.dev

![publishing blocked because one brand sent prices in cents](docs/screenshot.png)

Creators are paid a share of the sales their links bring in. Someone has to decide each morning whether yesterday's numbers are right enough to pay from. This pipeline loads clicks, orders and returns, credits each order to a creator, checks the result and says yes or no. The data is invented.

## Try it

1. Press **Load next day**. The verdict stays **Yes. Safe to publish.** The check **No order is paid twice** reports 30 rows that arrived a second time. The brand reconciliation warns, because some of that day's orders have not arrived yet.
2. Press **Load next day** again. The verdict turns to **No. Publishing is blocked.** One brand sent its prices in cents.
3. Press **Hold bad rows**. Publishing is allowed without those orders, and **Brand reconciliation** shows what is missing. Press it again to release them.
4. Press **Load corrected file**. All orders are back at their real prices and publishing is allowed.
5. Press **Load next day**. Late orders arrive, and **Earlier days that changed** shows the old and new commission. **Work this run did** shows that only two of four days were rebuilt.

## Why it is built this way

- The newest copy of each order wins, so a file sent twice or a corrected file needs no manual cleanup.
- Only the days a delivery can change are rebuilt, because reading everything every morning costs more as history grows. A check compares that with a full rebuild, row by row.
- A wrong price blocks publishing. A mismatch with a brand's report only warns, because late orders cause it on normal days.
- The page shows the SQL that ran, so a finance or analytics partner can check the rule that pays people.

## Technical details

- Python 3.11, FastAPI, and SQL run by DuckDB in memory. One page of plain HTML and JavaScript.
- Credit rule: last click by the same shopper on the same brand in the 7 days before the order. Window functions pick the newest order copy and the last click.
- Each request replays the deliveries up to the chosen day into a fresh database, so visitors cannot disturb each other and a restart loses nothing.
- Tests: pytest covers duplicates, the price block, holds, the corrected file, late orders, returns, the API, and incremental against full rebuild on every day. CI runs them.
- Not included: a scheduler, Spark or Kafka, a warehouse, sign-in, currencies.

```sh
docker build -t creator-earnings-pipeline . && docker run -p 8080:8080 creator-earnings-pipeline
```
