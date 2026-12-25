# Month-end portfolio rebalance console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://portfolio-calc-etl-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A month-end rebalance is only as good as the prices that feed it. This app loads a set of
data feeds, rejects bad rows with a reason, works out the trades to make, and checks the
totals.

**Live demo: [portfolio-calc-etl-console-demo.tanglement.dev](https://portfolio-calc-etl-console-demo.tanglement.dev)**

All securities, prices and holdings are invented.

![Pipeline stages, checks and results after a clean month-end run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/portfolio-calc-etl-console/docs/main.webp)

## Try it

1. Press **1. Run a clean month-end feed**. Four stage cards appear with their counts, five checks pass, and the largest trades are listed.
2. Press **2. Run a feed with vendor errors**. Five price rows and one duplicate security are rejected. That is above the 8% limit, so the run stops before loading.
3. Press **3. Same bad feed, halt threshold 15%**. The run finishes, and the rejected rows are listed with the rule that rejected each one.
4. Press **4. Tighter 3% position cap**. The largest target weight drops to 3%.
5. Type `0.01` in **Position cap** and press **1. Run a clean month-end feed**. The run is refused, because 60 securities at 1% each cannot add up to 100%.

## What it does

The app is one page with these parts.

- **Run buttons and fields:** four prepared runs, plus fields for the position cap, value tilt, profit tilt and reject limit. A blank field keeps the prepared run's own value, or else the value in the config file.
- **Pipeline:** a card for each stage that ran. A stopped run ends at the card for the stage that stopped it.
- **Checks:** after a finished run, pass or fail for the checks listed in the config, with the numbers behind them.
- **Results:** securities in the portfolio, trade count, turnover, tracking error, largest weight, and each sector's weight against the benchmark.
- **Largest trades:** up to 12, each with price, current weight, target weight and shares to buy or sell.
- **Rejected rows:** id, feed, rule and detail.
- **Configuration:** the text of `pipeline.yaml`.

## Why it is built this way

- **A feed with too many bad rows stops the run.** When rejected rows divided by price rows exceed the limit, you get the reasons and no trades. Rejected security records count toward the top number only, and a feed just under the limit goes through.
- **The default limits live in a config file.** `pipeline.yaml` holds the row limits, the tilts, the cap and the list of checks. The overrides of the prepared runs, the check allowances and the four stages are written in Python.
- **Results are checked after they are calculated.** The checks ask that target weights add to one and stay at or under the cap, current weights add to one, buys and sells nearly cancel, and price rows are loaded or rejected. A failed check is shown, and the trades are still listed.
- **An impossible cap is refused early.** A cap too small to reach 100% across 60 securities returns an error before any stage runs. The test counts 60, not the rows loaded, so a cap just above that line can pass and then fail the checks.

![A run stopped before loading, with the rejected rows and their rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/portfolio-calc-etl-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  Y[pipeline.yaml] --> E
  A --> E[Engine]
  F[Seeded feed generator] --> E
  E --> R[Row rules] --> Q[(SQLite in memory)]
  Q -->|two totals| C[Weights, trades and checks]
  R --> C --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Config | PyYAML |
| Staging table | SQLite in memory |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/portfolio-calc-etl-console
pip install -e ".[dev]"
pytest -q
uvicorn etlcalc.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Row rules:** a price is rejected when it has no security record, is below 0.5, is more than 5 days old, or moved more than 50% from the prior price. A repeated security record is dropped.
- **Weights:** company size, tilted toward high book-to-market and high profitability, then capped. The excess over the cap moves to the names still under it.
- **Tracking error:** a simple model with a fixed volatility per sector and fixed links between securities. It is not investment advice.
- **Data:** the feeds are generated from a fixed seed, so a run with the same settings gives the same result. The vendor errors are planted on purpose.
- **Privacy:** there is no sign-in, and the app stores no run.
- **Tests:** pytest covers the engine, the config checks and the API.
- **Not included:** real market data, a scheduler and order placement.
