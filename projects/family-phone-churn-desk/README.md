# Family phone churn desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://family-phone-churn-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A company sells a phone plan with AI check-in calls to families of older people. Finance,
growth and product teams each report a different churn rate for last month. This page shows
one agreed number, how it differs from the Finance count, and which groups drove the rise.

**Live demo: [family-phone-churn-desk.demo.tanglement.ai](https://family-phone-churn-desk.demo.tanglement.ai)**

All families, phones, calls and spend are invented.

![Four churn numbers side by side, with the agreed one highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-phone-churn-desk/docs/main.webp)

## Try it

1. Press **Reset sample data** at the bottom. The four cards show 4.4% (agreed), 9.4% (Finance), 2.8% (Growth) and 9.0% (Product). Press **Show SQL** on a card to read its query.
2. Under **From Finance's count to the real one**, find the row **Paused, for example a hospital stay** and press the first family. Its **Billing reason** is pause and its **Agreed outcome** is paused, not lost.
3. Under **Why did churn go up since October?**, press **Phone set up**. Phones set up after 7 days show churn of 12.0% in November, up from 9.1%. Press **How they heard of us** and look at the tv row.
4. Press **Send a half-finished billing export**. A red line says the load was blocked, the checks show which rules failed, and the cards do not move.
5. Press **Run nightly load**. A new load publishes and the red line goes away.

## What it does

| Part | What it does |
|---|---|
| Four numbers | The agreed churn rate beside the Finance, Growth and Product versions, each with its SQL |
| From Finance's count to the real one | Takes plan changes, pauses and quick returns out of the Finance count |
| Why did churn go up since October? | Splits the change by channel, phone setup, first check-ins or plan |
| Which channel brings families who stay? | Signups, setup speed, share still here and spend per kept family |
| Retention by signup month | For April to October 2026 signups, the share still a customer one to six months later |
| Data pipeline | Runs a good or broken load, shows the checks for the latest run and lists the last 8 runs |

## Why it is built this way

- **One SQL file decides whether an ended subscription is a lost family.** It marks a pause, a plan change, or a new start within 14 days as not churn, and the agreed number is built on that table. The limit: the Finance, Growth and Product cards run their own queries.
- **A load that fails a blocking check is not published.** It is built in a fresh in-memory database, and it replaces the live one only if it passes. Blocking checks cover repeated subscription ids, a price of zero or less, an end date before the start, and a source with under 80% of the rows of the last good load. The limit: a wrong value outside those checks goes through.
- **The old counts stay next to the agreed one.** A reader can see where their own number came from. The step-by-step walk explains the Finance count only, not Growth or Product.
- **The answer to "why" shows its doubts.** The change is split into group size and group rate. Each group gets a 95% Wilson range, and a group with fewer than 20 lost families is marked as few. The limit: it shows who left, not why they left.

![A blocked load: the red line and the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-phone-churn-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[seed.py invented exports] --> L[Load into DuckDB]
  L --> S[Staging and mart SQL]
  S --> C{Blocking checks pass}
  C -->|yes| P[Live database]
  C -->|no| K[Keep last good load]
  P --> A[FastAPI] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Warehouse | DuckDB, in memory |
| Screen | HTML and JavaScript, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn famchurn.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. Visitors share one copy of the data.
- **Data:** `seed.py` makes billing, CRM, product and marketing exports from a fixed seed, with late phone setup built in as a cause of churn. A restart or a reset brings the seeded data back.
- **SQL:** a small runner executes the staging, mart and check files in order when data loads. Each of the four cards has its own query file, run when the page asks for numbers. This is not dbt.
- **Checks that only warn:** duplicate CRM records, lost families with no CRM churn mark, and phones with no billing family.
- **Limits:** the history is invented and short, with new families signing up from April to November 2026.
- **Tests:** the churn rule, the sums adding up, the setup finding, the blocked load and error replies.
- **Not included:** live source connectors, a scheduler, a real warehouse, sign-in.
