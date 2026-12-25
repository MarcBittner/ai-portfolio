# Keeping a card transaction API fast, and finding out why it slowed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://merchant-data-api-debug-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Developers and data analysts wait when an API over card transactions slows down as the table
grows. This page shows a paging method that avoids skipping rows, two common slowdowns found
from what the database did, and a day of data sent as a stream.

**Live demo: [merchant-data-api-debug-desk-demo.tanglement.ai](https://merchant-data-api-debug-desk-demo.tanglement.ai)**

All merchants and transactions are invented.

![A comparison of two paging queries with their query plans](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-data-api-debug-desk/docs/main.webp)

## Try it

1. Leave **Merchant** at 1 and **Rows to skip** at 60000, and press **Compare paging**. You see both query plans. The cursor plan shows a range condition on the time column.
2. Press **Walk three cursor pages**. You see three pages of row ids, each with its query count and time, and the next cursor.
3. Under Deploy A press **Run as shipped**, then **Apply fix and run**. The request goes from 51 queries to one.
4. Under Deploy B press **Run as shipped**, then **Apply fix and run**. The plan changes from reading the table to an index search.
5. Leave **Day** at 2026-10-01 and press **Stream the export**. The page compares the settled rows in the file with a summary computed in SQL.

## What it does

| Part | What it does |
|---|---|
| Paging | Shows the plan and time of an offset query and of a cursor query |
| Slowdown A | A list that loads each row's merchant separately |
| Slowdown B | A merchant total since 2026-10-01 with its index dropped |
| Export | One JSON line per transaction of a chosen day, settled and declined |

## Why it is built this way

- **A cursor page starts where the last one ended.** The query asks for rows after the last time and id, and an index on merchant and time serves it. An offset query still has to walk past each skipped row.
- **A finding comes from two measurements.** For the query under test, ten or more statements is reported as loading row by row. For the page's one-table queries, a plan that reads the whole table without an index is reported as a missing index. Other causes are not detected.
- **The export is sent as it is read.** The server reads rows 500 at a time. The demo page itself collects the whole file before counting it.
- **The transaction API asks for a key.** The list and export calls need it. The key is printed on the page, and the calls under the demo path need none.

![The missing index finding with the plan before the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-data-api-debug-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> V[Django views]
  C[API caller] --> V
  V --> S[Queries and measuring]
  S --> D[(SQLite file)]
  S --> F[Findings from count and plan]
  V --> D
  V --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, Django 5 |
| Data | SQLite, filled from a fixed seed |
| Page | One static HTML file with its script inside |
| Container | Python 3.12 with gunicorn |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/merchant-data-api-debug-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src DJANGO_SETTINGS_MODULE=desk.settings python -m django runserver 8080
```

Open http://localhost:8080 in a browser.

## Technical details

- **Data:** 120,000 transactions across 40 merchants over 90 days, weighted so the first merchant has the most. The database is a file, filled on first start. If that start finishes, later starts reuse it.
- **Calls:** `GET /api/v1/transactions?merchant=&limit=&cursor=` and `GET /api/v1/export/daily?day=`, with the key in `X-Api-Key`. A successful list call reports `X-Query-Count` and `X-Query-Ms` headers. A page holds at most 200 rows.
- **Slowdown B:** it drops the real index while it runs, then tries to restore it. Calls to the transaction API in between can run without it, and a failed or interrupted restore leaves it dropped.
- **Limits:** this is SQLite, not a production server. Its plan wording and timings differ, and timings vary between runs.
- **Tests:** among them the key check, cursor walks, bad input, both findings and fixes, and the export against the summary.
