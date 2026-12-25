# Pharmacy claims extract gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-claims-extract-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A pharmacy benefits team sends each plan sponsor a monthly file of claims and a dashboard.
A late file or a renamed column can make both wrong without anyone noticing. This app blocks
the file until the claim files add up, and shows where the paid total came from.

**Live demo: [pharmacy-claims-extract-gate-demo.tanglement.dev](https://pharmacy-claims-extract-gate-demo.tanglement.dev)**

All plans, claims and files are invented.

![Three files and the plan sponsor dashboard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-claims-extract-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. All three plans read Held because the mail-order file is missing.
2. Press **Land mail-order file**. It is rejected: a column has a new name. Then press **Map amt_plan_paid to plan_paid and replay**, and it reconciles.
3. Press the dollar figure on the Northfield Schools plan. You see counted, reversed and duplicate rows by file, three held rows with reasons, and masked notes.
4. Type a reason in the **Reason** box, press **Sign off held rows**, then **Publish extract** on that plan.
5. Press **Download CSV**. The file carries member tokens in place of member ids.

## What it does

| Part | What it does |
|---|---|
| Files | Each file's state, row count, declared total and held rows |
| Plan sponsor dashboard | Paid total, claim count, generic rate and what blocks publishing |
| Held rows | Rows left out, with the reason for each |
| Published extracts | Stored files with a SHA-256 checksum |
| Pipeline runs | Rows in, rows out and time for each stage |

## Why it is built this way

- **Rows are stored as sent before they are checked.** A column mapping can then replay them without asking the sender again. The limit: that landing table keeps member ids and notes unmasked.
- **A file must match its own trailer.** Loaded plus held rows must equal the declared count and dollars, to the cent. The limit: a wrong value that keeps the totals right passes.
- **One SQL view decides which loaded claims count.** The dashboard, the breakdown and the extract read it. The limit: a published extract is a stored copy and does not update.
- **A plan with held rows needs a sign-off before publishing.** The limit: there is no sign-in, so any visitor can sign.

![The breakdown of one figure with held rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-claims-extract-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Claim files] --> L[Landing table] --> C{Columns match?}
  C -- no --> R[Rejected] --> M[Column mapping] --> C
  C -- yes --> T[Transform and mask] --> V[SQL view]
  T --> H[Held rows]
  V --> G{Gate}
  H --> G
  G -- clear --> E[Extract]
  V --> D[Dashboard]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Database | PostgreSQL through psycopg |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later and a PostgreSQL server with an empty database. The app and the tests drop and recreate its tables.

```bash
export DATABASE_URL=postgresql://localhost/claimgate
pip install -e ".[dev]"
pytest -q
python -m claimgate
```

Open http://localhost:8080.

## Technical details

- **Held rows.** A row is held when it has no member id, a drug code that is not 11 characters, or a year-month-day fill date outside the month.
- **Privacy.** Social security numbers, birth dates, phone numbers and emails in common formats are masked in notes. Other forms pass.
- **Member tokens.** A keyed hash. The default key is in the code, so set `MEMBER_TOKEN_KEY` for real data.
- **Operations.** `/health` for probes and `/metrics` in Prometheus text format.
- **Deploy files.** `deploy/` holds a Kubernetes manifest and an Argo CD application, with a placeholder image. They have not been applied here.
- **Tests.** They cover the replay, matching totals and the absence of raw identifiers in an extract.
- **Limits.** No sign-in and no real file transport. Visitors share one dataset, reset when the app starts.
