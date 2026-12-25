# Allowed, metered and billed for each model API call

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://usage-billing-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that sells speech and language model APIs must decide before each call whether the customer may run it and can pay. Afterwards it must bill the right amount and notice when the numbers disagree. This app shows that path for three customers.

**Live demo: [usage-billing-path-demo.tanglement.dev](https://usage-billing-path-demo.tanglement.dev)**

All the data is invented.

![The billing page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/usage-billing-path/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Customer** is Northline Contact Center and **Product** is speech-to-text. Press **Send request**: allowed, charged $0.048. Press **Send same request again**: it is not charged twice.
2. Set **Team** to research, **Product** to LLM gateway and **Quantity** to 2000000, then press **Send request**: refused, over this team's spend limit.
3. Under **Launch a product without billing code**, press **Launch product**. The new product is selected in the first section. Press **Send request**, then read the invoice: 3 credits asked, 10 billed (the minimum).
4. Press **Lose a usage event**, then **Run reconciliation**: an alert names the request that was charged and will not be invoiced. Press **Repair** and the gate and ledger totals agree again.

## What it does

- **The check in front of every request**: plan, rate limit, balance and team limit, then the charge.
- **Invoice from raw usage**: lines per product, a monthly commitment prorated by days, credits and top-ups.
- **Launch a product without billing code**: one row with unit, price, billing step and minimum.
- **Reconciliation: catch it before finance does**: compares what was charged, what was recorded and what was paid.

## Why it is built this way

- **The check and the charge are one step.** They run in a single Redis script, so two requests cannot both spend the last dollar. Limit: the running totals live in Redis, which this demo does not save to disk.
- **A repeat does not bill twice.** The gate remembers a request ID for a day and the ledger is keyed on it. Limit: after that day the gate would charge the same ID again.
- **A lost record can be found.** Reconciliation compares the usage queue with the ledger and the payments with the credits. Limit: the queue is trimmed at about 5000 events.
- **Money is whole millionths of a dollar.** The amount due is rounded to cents at the end. Limit: each charge is itself rounded to a millionth.

![The reconciliation section with an alert](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/usage-billing-path/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Call[API request] --> Gate[Redis script]
  Gate --> Queue[Redis stream]
  Queue --> Ledger[PostgreSQL ledger]
  Ledger --> Invoice[Invoice]
  Pay[Simulated card processor] --> Credits[Credits]
  Queue --> Rec[Reconciliation]
  Ledger --> Rec
  Credits --> Rec
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Ledger | PostgreSQL through psycopg |
| Check and queue | Redis, with a stream and a consumer group |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or later and a PostgreSQL and Redis server you can write to. The app drops and rebuilds its tables on start, so use an empty database.

```bash
export DATABASE_URL=postgresql://localhost/billing
export REDIS_URL=redis://localhost:6379/0
pip install -e '.[dev]'
pytest -q
python -m billpath
```

Then open the local address on port 8080.

## Technical details

**Privacy.** The customers, prices and payments are made up. There is no sign-in, so whoever reaches the page can send requests.

**Limits.** The demo holds one billing month and its visitors share the data. A real card processor is not used. The queue is a Redis stream; a cloud queue would take its place in a larger setup.

**Data.** Three customers on three plans, four products and their teams are written in `core.py`.

**Tests.** The tests cover discounts and the minimum, repeat requests, refusals, a new product, proration, a lost event and a lost or repeated payment notice. They are skipped unless both server addresses are set.

**Not included.** No API keys, tax, settling an estimate after a call ends, or more than one billing month.
