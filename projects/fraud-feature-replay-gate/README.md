# Fraud Feature Replay Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fraud-feature-replay-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A fraud model gets a new feature. On past orders it looks great, because the past already
contains chargebacks that arrived weeks after each order. This app runs the feature again the way
checkout would have seen it, and says whether the win is real.

**Live demo: [fraud-feature-replay-gate-demo.tanglement.dev](https://fraud-feature-replay-gate-demo.tanglement.dev)**

All orders, buyers and chargebacks are invented.

![The submitted feature: the backfill promises a large saving that production would not see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-feature-replay-gate/docs/screenshot.png)

## Try it

1. Open the page. The feature counts chargebacks at the delivery address. The backfill says it cuts loss by $19,255.
2. Press **Replay as production**. The verdict turns to **Do not ship: the feature reads the future**. Production would save $6,746. Below, press an order to see which chargebacks loaded too late for its checkout.
3. Press **Fix 1: dispute date**. It still leaks: 422 orders change, because a dispute takes days to reach the warehouse.
4. Press **Fix 2: load date**. No order changes, and the verdict is **Ready for a shadow run** with $12,173 saved.
5. Set **Test weeks** to the newest range. The verdict becomes **Too early to judge**: only 29% of the expected chargebacks have loaded.

You can also type your own SQL. **Tables you can read** lists the columns.

## What it does

| Part | What it does |
|---|---|
| The feature | A SQL editor with four versions, the approval rate and the test weeks |
| What it is worth | The verdict, its reason, and loss with and without the feature |
| Orders the backfill stopped by knowing the future | The changed orders that cost most, with the dates of the related chargebacks |
| Copy review note | The verdict, the figures and the SQL as text for a review |

## Why it is built this way

- **The leak is found by running the query, not by reading it.** The SQL runs once on the full tables. Then it runs again for each training and test day, on rows loaded before that midnight. A different value is a leak. The replay covers a nightly feature job, not features updated within the day.
- **Orders of one day are kept apart.** If two share a buyer, device or address, they are scored in separate runs. The rest of the day is split in two at random. A query that compares same-day orders in another way is caught when it touches many orders, but one that touches only a few can slip through.
- **Less loss is not bought with more declines.** Both models approve the same share of orders. Loss is chargeback amount only, so margin and fees are left out.
- **Declined orders are not ignored.** They have no outcome. The live model lets 10% of its declines through at random, and each of these counts ten times. There are few of them, so the range is wide.
- **A clean feature can still be refused.** The 95% range must lie above zero, and 95% of the expected chargebacks must have loaded. The range redraws whole addresses, since one address is often one fraud ring. It does not cover the luck of training.

![After Fix 1: a chargeback disputed before the order but loaded after it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-feature-replay-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page: SQL and settings] -->|POST /api/run| G[SQL check]
  G --> B[Backfill: all rows]
  G --> R[Replay: rows loaded before each day]
  B --> D[(DuckDB in memory)]
  R --> D
  B --> M[scikit-learn: train with and without the feature]
  M --> E[Loss at the same approval rate]
  R --> E
  E --> V[Verdict and changed orders]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Uvicorn |
| Feature runs | DuckDB, NumPy |
| Models | scikit-learn, `HistGradientBoostingClassifier` |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fraud-feature-replay-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn replaygate.main:app --port 8080
```

Or with Docker:

```bash
docker build -t fraud-feature-replay-gate .
docker run -m 256m -p 8080:8080 fraud-feature-replay-gate
```

## Technical details

- **Data:** 115,200 orders over 480 days, made in memory from a fixed seed. The seed was picked because it shows a clear case. On eight other seeds the submitted feature was stopped and Fix 2 passed, saving $7,049 to $12,374.
- **Dates:** the models train on 210 days. The test starts 90 days later and lasts 56 days. Training labels are the chargebacks loaded when the test began.
- **Your SQL:** one SELECT over three tables. Other tables, files, clock functions and random functions are refused. The backfill, the training days and the test days may each take 15 seconds, then the run stops.
- **Privacy:** there is no sign-in. SQL and recent results are kept in memory and are gone after a restart. **Reset sample data** only changes your own tab.
- **Tests:** `tests/test_replay.py` checks the replay on five orders worked out by hand. `tests/test_evaluate.py` checks the loss estimate against a known truth. `tests/test_app.py` checks the figures above.
- **Not included:** Spark, uploads of your own tables, a feature store connection, and the shadow run itself.
