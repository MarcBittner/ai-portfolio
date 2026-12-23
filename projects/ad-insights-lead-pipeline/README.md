# ad-insights-lead-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ad-insights-lead-pipeline-demo.tanglement.dev

![lead pipeline screen](docs/screenshot.png)

A marketing team buys leads with Meta ads. Leads keep arriving for days after the click, so Meta rewrites past days, and a warehouse that loads only yesterday reports too few leads and too high a cost. This daily load shows the gap, closes it, and ranks ad sets by what a qualified lead costs, not just any lead. All data is invented.

## Try it

1. Open the page. The **Matches Meta today** check reads **Fail** and the two cost per lead tiles disagree.
2. Set **Reload window** to **Last 7 days**. The check passes and both tiles show the same cost.
3. Read the **Cost per lead against cost per qualified lead** table. The ad set with the cheapest leads is last on cost per qualified lead.
4. Set **Reload window** back to **Yesterday only**, tick **API renames a field** and press **Run next day's load**. Eight rows are quarantined and **Schema contract** and **Freshness** fail.
5. Untick it and tick **API rate limit**. The load log lists each wait and retry, and the day loads.

## Why it is built this way

- The load reloads a trailing window and upserts on date and ad. Restated days are corrected and a rerun cannot duplicate rows.
- A row that breaks the contract is quarantined, not guessed at. The older value stays and the check says so.
- The browser pixel and the server send the same event id, and conversions are counted by distinct id. A double fire or a blocked pixel does not change the count.
- Spend and Meta leads are summed before they meet CRM leads in SQL, so the join cannot multiply spend.

## Technical details

- Python 3.11 and FastAPI. The warehouse is SQLite, built in memory for each request from [schema.sql](src/adpipe/schema.sql) and [marts.sql](src/adpipe/marts.sql).
- A stand-in ads API gives cursor pages, numbers as strings, rate limit and server errors, and restated lead counts. Retry waits are counted, not slept.
- Results depend only on the controls, so visitors cannot disturb each other.
- A lead is qualified at a CRM score of 60 or more. ROAS uses an assigned value per qualified lead, not booked revenue.
- Tests: pytest covers paging, retries, giving up, the reload window, upserts, the contract, dedup and the API. They run in CI.
- Not included: a real Meta connection, an orchestrator such as Airflow, a cloud warehouse such as BigQuery, sign-in.

```sh
docker build -t ad-insights-lead-pipeline . && docker run -p 8080:8080 ad-insights-lead-pipeline
```
