# family-phone-churn-desk: one churn number from billing, CRM, product and marketing data

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://family-phone-churn-desk-demo.tanglement.dev

![three churn numbers, the steps between them, and why churn rose](docs/screenshot.png)

A company sells a phone plan with AI check-in calls to families of older people. Finance, growth and product each report a different number of families lost last month. This desk shows one agreed number, the steps between it and Finance's count, what drove the rise, and what the data cannot say. It also refuses a bad data load instead of publishing it. All data is invented.

## Try it

1. Press **Reset sample data** at the bottom. The four cards at the top show 4.4% (agreed), 9.4% (Finance), 2.8% (Growth) and 9.0% (Product). Press **Show SQL** on any card.
2. In the **Paused, for example a hospital stay** row, press the first family name. Its billing row says `pause` and its agreed outcome is `paused`, not lost.
3. Under **Why did churn go up since October?** press **Phone set up**. Families whose phone was set up after 7 days churn at 12.0%, up from 9.1%. Press **How they heard of us** to see the same rise under `tv`.
4. Press **Send a half-finished billing export**. A red line says the load was blocked, the checks show which rules failed, and the numbers do not move.
5. Press **Run nightly load**. The load publishes and the red line goes away.

## Why it is built this way

- One SQL table decides what an ended subscription means. Every agreed metric reads that table, so the rule cannot drift between dashboards.
- The old dashboard queries are kept beside the agreed one. People accept a new number faster when they can see where theirs came from.
- A load is built in a fresh database and replaces the live one only if no blocking check fails. Readers never see half a load.
- The answer to "why" splits the change into group size and group rate, gives a likely range, and names groups too small to read.

## Technical details

- Python 3.11, FastAPI, DuckDB as the warehouse. Plain HTML and JavaScript, no build step.
- SQL files in `src/famchurn/sql`: staging, marts, one file per metric, one file per check. A small runner executes them in order. This is not dbt.
- Four sources: billing, CRM (with duplicate and late hand-typed records), product check-in calls and marketing spend. `seed.py` generates them from a fixed seed, with late phone setup built in as the cause of churn.
- Likely ranges are 95% Wilson intervals.
- Tests: the churn rule on hand-made rows, the bridge adds up, the split adds up to the change, the bad load is blocked. Run in CI.
- Not included: a real warehouse, a scheduler, live source connectors, sign-in. Data resets on restart and visitors share it.

```sh
docker build -t family-phone-churn-desk . && docker run -p 8080:8080 family-phone-churn-desk
```
