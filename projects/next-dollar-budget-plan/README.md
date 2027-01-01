# Where should next month's ad money go?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://next-dollar-budget-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

Three online brands share one ad budget. Ad platforms can count a sale twice, or claim buyers who
would have come anyway. This page checks the claims and shows what moving money would earn.

**Live demo: [next-dollar-budget-plan-demo.tanglement.dev](https://next-dollar-budget-plan-demo.tanglement.dev)**

All brands, customers and figures are made up.

![The sentence for the meeting, the money slider and the profit chart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-dollar-budget-plan/docs/screenshot.png)

## Try it

1. Press **Check the numbers and show the plan**. 411 orders were counted twice since 10 December. Three are shown and the sentence is held.
2. Press **Count each order once**. The sentence appears: moving $40,000 from paid social for Brand B to video for Brand A adds about $20,200 of profit in twelve months.
3. Drag **Dollars moved** to the right end, $48,000. Profit reads $24,200, likely between $7,300 and $41,800. Cash is $8,300 short at first. Nothing past this was tested.
4. In the table, press the claimed figure for Brand B paid social, 1,211 struck through beside 800. You see the SQL and the rows behind it.

## What it does

| Part | What it does |
|---|---|
| Counted-twice box | Brand, channel, first day and three orders whose copies did not merge |
| Meeting sentence | Written by code from the calculated figures |
| Move and chart | Two pickers, one slider, a year's profit with its range, cash short early on |
| Table | Twelve rows: spent, claimed, really added, cost for each, months to pay back |

**Really added** means new customers who would not have come without the ads. Six rows have tests in pairs of regions, where a coin chose which got the change. The other six keep their money, and the page says why.

## Why it is built this way

- **A double count is shown, not guessed.** Each purchase reaches the platform from the browser and from the shop's server. The checks join the platform's order numbers to the shop's orders and apply the merge rule: same event name, same event id, within 48 hours.
- **The range assumes nothing about the shape of the data.** For each candidate return, all 1,024 ways the ten coins could have fallen are tried. In 500 made-up tests with a known answer, the 95% range held it 476 times.
- **The next dollar steers the plan.** The receiving row uses a test of half as much money again. The giving row uses a test of no ads, its average, which does not understate the loss. No forecast goes past what was tested.
- **Young customer groups are not counted as zero.** A group four months old is left out of month five. Worth is price less product, shipping, fees and refunds.
- **The checks have a score.** Of 40 made-up weeks, 18 carry a planted fault. The checks name 17, miss 1 and raise no false alarm. The miss: an unmarked renewal whose first order predates the history.

![Three orders counted twice, each with its two copies side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-dollar-budget-plan/docs/detail.png)

## Who runs it this way

- Meta's SDK: a server and a browser event are matched by event id with event name ([event.py](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/serverside/event.py)). The 48-hour window is from Meta's [guide](https://developers.facebook.com/documentation/ads-commerce/conversions-api/deduplicate-pixel-and-server-events), not opened while building.
- [Trimmed Match](https://github.com/google/trimmed_match) takes the same pair differences but is for research only. It is not used here.
- [GeoLift](https://github.com/facebookincubator/GeoLift) is another open tool.
- Google's Meridian models [diminishing returns](https://github.com/google/meridian/blob/main/meridian/model/adstock_hill.py).
- A Shopify [example app](https://github.com/Shopify/claude-for-commerce-examples/blob/main/merchant/api/orders.py) reads these order fields.

## Architecture

```mermaid
flowchart LR
  G[data.py: made-up shop] --> D[(DuckDB file)]
  D --> C[checks.py: reconcile orders and claims]
  D --> W[worth.py: margin by month]
  D --> S[stats.py: region test ranges]
  C --> R[report.py]
  W --> R
  S --> R
  R --> P[plan.py: the move]
  P --> A[FastAPI] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript, chart in SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | DuckDB, read-only at run time; the SQL is kept to what Snowflake also speaks and was not run on Snowflake |
| Tests and container | pytest, ruff, Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/next-dollar-budget-plan
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m nextdollar
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, nothing a visitor does is stored, no outside service is called. No language model is used.
- **Limits:** profit ranges pair the extremes of both tests. Doubt about later customer worth is not in them.
- **Data:** 18 months of orders in Shopify field names, made at image build. The price field does not subtract refunds.
- **Tests:** merge rule, order traps, young group, range, move limits, each figure's SQL.
- **Assumptions:** next month's budget equals last month's; tested returns and past repeat buying still hold.
- **Left out:** a mix model, a question box, stock, team boards and sign-in.
- **Main choice:** a sign-flip range on region pairs, not a synthetic control, because the pairs were chosen by coin.
- **At ten times the size:** count in the warehouse and load only the counted tables; sample the sign patterns if tests have many pairs.
- **People's data:** none here. Check privacy duties before loading real orders.
