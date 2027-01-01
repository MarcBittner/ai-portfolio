# Which checks would have caught the wrong sales report?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sales-report-check-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A sales report can be wrong while every load job succeeds. This app learns data checks from two good
months, runs them on the bad month, and shows what each one caught and what it was worth in dollars.

**Live demo: [sales-report-check-finder-demo.tanglement.dev](https://sales-report-check-finder-demo.tanglement.dev)**

The shop chain, its stores and every sale are made up. Three errors were put in on purpose.

![The November total with and without the kept checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-report-check-finder/docs/screenshot.png)

## Try it

1. Read **November report as sent**: $90,292.41. Press **Find the checks for November**.
2. Read **The November total**. **With the kept checks** now says $83,513.75, which is what the tills really sold. Each error shows how far it moved the report.
3. Under **The proposed checks**, untick **Keep** on "A product's price in a country stays near what it sold for before."
4. Press **Run the checks again**. The pesos are back: the total reads $92,849.30.
5. Open **Show the query** on any check, then press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Made-up data | Three monthly tables, 7,325 rows. November has a day loaded twice, a store that stops sending after the 19th, and one day of pesos counted as dollars |
| Five proposed checks | Each has a sentence, a learned limit, its count of false alarms, the rows it flagged and its SQL |
| The November total | The total as sent, with the kept checks, and as the tills sold it |
| Keep boxes | Dropping a check leaves its error in the total |
| Show me in 4 steps | A short tour that closes on its last step |

## Why it is built this way

- **Limits come from clean months only.** Each check has one query that learns from September and October and one that returns failing rows. November is never used to learn.
- **False alarms are counted, not guessed.** For each of the 61 clean days, the limit is learned from the other 60 and tried on that day. A check that flags any of them is marked useless. The limit: 61 days cannot show a rare event.
- **A holiday sale is not an error.** The number of sale lines in a day has a range that includes the September sale, so the November sale passes. A narrower rule, takings within 25% of the average day, rang on 9 clean days.
- **One error needs one matching check.** The daily line count passes all three errors. The doubled day is no bigger than a sale day.
- **A useless check repairs nothing.** Its alarms cannot say which rows are wrong, so keeping it changes no total.

![The checks with their learned limits and the daily range chart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-report-check-finder/docs/detail.png)

## Who runs it this way

| Source | What it says, and what we took |
|---|---|
| [dbt data tests](https://docs.getdbt.com/docs/build/data-tests) | A data test is a SQL `select` that returns failing records, and zero rows means it passes. Every check here works like that |
| [dbt sources](https://docs.getdbt.com/docs/build/sources) | Freshness compares the newest load time with thresholds a person sets. Here the gap is per store and learned from sales dates |
| [AWS Glue dynamic rules](https://docs.aws.amazon.com/glue/latest/dg/dqdl.html#dqdl-dynamic-rules) | Rules can compare a current metric with its historical values. Our learned ranges follow that idea |
| [Great Expectations](https://docs.greatexpectations.io/docs/core/introduction/gx_overview) | An expectation is a verifiable assertion about data. Each check here is one sentence and one query |

The app runs none of these products. It runs its own SQL in SQLite.

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|kept checks| A[FastAPI]
  A --> C[checks.py: learn, find, repair]
  C --> D[(SQLite in memory)]
  G[data.py: made-up sales] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript, with an SVG chart |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory, built at start from a fixed seed |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/sales-report-check-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m salescheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing a visitor does is stored. The kept checks travel with each request, so two visitors cannot see each other's changes.
- **Limits:** five fixed checks. No upload, no typed queries, no sign-in.
- **Data:** all rows are made up. The peso rate of 18 is made up too.
- **Tests:** they cover the limits, the false alarms, the sale days, each dropped check and the dollar sums.
- **Assumption:** "what the tills really sold" is known because we made the data. Real work would wait for the store to send its file again.
- **Repair:** the app applies each fix itself to show its worth. A real check only raises the alarm.
- **Left out:** scheduling, alert routing and a score, so the page stays on one question.
- **Main choice:** simple limits a person can read. Not taken: a forecasting model, which is harder to explain when it rings.
- **Ten times the size:** summarise each day once, then learn from the summaries instead of rescanning rows.
- **Personal data:** none is held. With a real feed that names customers, read the privacy law that applies first.
