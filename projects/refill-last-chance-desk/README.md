# Refill last chance desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://refill-last-chance-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Health plans are scored on how many members keep taking their medicine: it has to cover 80% of the days (PDC,
proportion of days covered). Teams call members to remind them, but many calls go to people who already failed or never needed one. This desk works out the
last day a refill still helps each member, puts the calls in that order, and explains why a client's number differs.

**Live demo: [refill-last-chance-desk-demo.tanglement.dev](https://refill-last-chance-desk-demo.tanglement.dev)**

The members, claims and hospital stays are invented.

![The call list, with the last day a refill still helps each member](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refill-last-chance-desk/docs/screenshot.png)

## Try it

1. Read the first line: 15 last chances end in the next 30 days. Under **Your team**, calling in this order reaches 12 of them in time. The usual list, lowest result first, reaches 7.
2. Press **See the first call**. The year opens day by day. Move the slider **Next refill on** past the red line, and the result falls under 80%.
3. Set **Calls per working day** to 2. The usual list now reaches 3. This order still reaches 12.
4. Open **Why the client's number differs**. 15 of 190 numbers do not match. Press the row of `M-1004`: the client counted hospital days as missed days, and that moves the member across 80%.
5. Open **Use my own files**, change a line under **Pharmacy claims** and press **Count these files**. **Reset sample data** brings the sample back.

## What it does

| Part | What it does |
|---|---|
| Who to call | A dated call list for your team size, and the same calls in the usual order |
| Year chart | Bottles picked up, days covered, gaps, hospital days and the last safe day |
| Which goal can still be reached | Best possible rate per measure against a goal you set |
| When the last chances end | Deadlines per week up to the end of the year |
| Why the client's number differs | Looks for the counting rule or the missing fill behind a difference |
| Use my own files | Reads your CSV files and names the line it cannot read |

## Why it is built this way

- **The deadline orders the list, not the score.** A member at 82% can be days from failing, and one at 60% may be past help. Limit: the counts assume that each call leads to a refill, so they are an upper bound.
- **Days are counted one by one.** An early refill of the same drug starts when the last bottle ends. Hospital days leave the count, and the pills at home wait. Limit: it follows the public description of the measure and is not certified.
- **The client's number is reproduced, not argued with.** The desk recounts with rules switched off, or with one fill left out, and looks for a result within half a point. Limit: a fit is not proof. If a second mix of rules or a second fill fits, it says so, and if none fits, it says that.
- **Billing noise is settled in SQL first.** A claim that was billed, reversed and billed again is one fill, with the last billed supply. Limit: this needs the same prescription number and date on the lines.

![One member's year under our count and under the client's count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refill-last-chance-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Claims, members, stays, client report] --> B[React page with D3 charts]
  B -->|POST /api/outreach| L[load.py: checks each line]
  B -->|POST /api/timeline| L
  L --> S[(SQLite in memory: claims.sql)]
  S --> P[pdc.py: day count, last safe day, tie-out]
  P --> C[plan.py: calls per day] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, D3, built with Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Claims | SQL views in SQLite, in memory for one request |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm test && npm run build && cd ..
python -m uvicorn refill.main:app --port 8080
```

## Technical details

- **Privacy:** the server counts the files of one request and does not store or log their content. The browser remembers them until **Reset sample data**. There is no sign-in, so use test data or pseudonyms.
- **State:** each request carries its files, so two visitors cannot disturb each other and a restart loses nothing.
- **API:** two JSON endpoints, described at `/docs`.
- **Tests:** the expected numbers were worked out by hand and are explained in `tests/test_pdc.py`. A slow day-by-day count checks the fast one on the whole sample.
- **Data:** `scripts/make_sample.py` writes the sample from a fixed seed.
- **Dates:** claims dated after **Today** are left out and counted in a note, so an earlier date shows what was known then.
- **Limits:** 1,500 members, 40,000 claim lines and 4 MB per request. One drug list per measure is built in. Public holidays are not known.
- **Not included:** hospice and kidney disease exclusions, gaps in enrolment, combination pills, and live links to a claims system.
