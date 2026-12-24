# Drug Price Lookup API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drug-price-lookup-api-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A health plan's pharmacy team is asked what a costly drug costs. The answer depends on the
date and on which price file it came from. This app gives the price in effect on a chosen day,
names the file behind it, and checks what an AI writes before showing it.

**Live demo: [drug-price-lookup-api-demo.tanglement.dev](https://drug-price-lookup-api-demo.tanglement.dev)**

All drugs, prices and price files are invented.

![Lookup screen with the list price and plan net price of a drug beside a question and its answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-price-lookup-api/docs/main.webp)

## Try it

1. Leave **Signed in as** on **Pharmacy analyst**. The first drug, Arvelix, shows a **List price** of $3,380.00 and a **Plan net price** of $2,105.40, each with its file. Set **Price as of** to 1 January 2027 and the list price becomes $3,495.00.
2. Press **Ask** under the question about March 2026. The answer gives $3,220.00, effective 2026-01-01. The line below says who wrote it.
3. Open **Price files**. The file `list-price-2026-07.csv` has three rejected rows, each with its reason.
4. Open **AI answer checks** and press **Check this answer**. The prepared sentence is blocked: it states a price that is not in the record, and names no file and no date. Edit it and try again.
5. Set **Signed in as** to **Member services** and open **Price files**. You get a 403. On **Lookup** the plan net price is gone.

## Screens

| Screen | What it does |
|---|---|
| Lookup | The price of one drug on one day, and a box for questions in plain words |
| Price files | Four files, rows loaded against rows read, and why a row was rejected |
| AI answer checks | Seven questions with known answers, and a box to test a sentence of your own |

## How the AI is kept honest

- **Code finds the record, the model only words it.** Plain code picks the drug and the date from the question and runs the same lookup as the API, under the caller's role. Limit: it reads an ISO date or a month with a year. "Last spring" falls back to the date on the screen.
- **A reply with a price that is not on file is thrown away.** Dollar amounts and dates must match the record, and the reply must name a source file and an effective date. If not, a fixed sentence built from the record is shown. Limit: the check reads digits, not meaning. A price spelled out in words, or the net price called the list price for an analyst, gets through.
- **The database refuses the net price too.** The handler checks the role, and the query runs under a PostgreSQL role with no right to read that view. Limit: **Run known-answer checks** runs its analyst questions for whoever is signed in, so member services can read two sample net prices there.
- **A missing price is called missing.** No row in effect on that day gives "No price on file", not zero and not the nearest guess. Limit: a rejected row leaves the older price standing, and only the **Price files** tab tells you.

![AI answer checks with a sentence blocked and the reasons listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-price-lookup-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI adapter, stands in for the API gateway]
  A -->|gateway event with a role| H[Six Lambda handlers]
  H -->|read-only, one role per user type| V[Approved views] --> D[(PostgreSQL)]
  F[CSV price files] --> K[Row checks] --> D
  H -->|record and question| M[Chat endpoint, optional]
  M --> C[Reply check] --> H
```

## Stack

| Layer | Choice |
|---|---|
| Handlers | Python 3.11, written as AWS Lambda functions |
| Local server | FastAPI and Uvicorn |
| Data | PostgreSQL 15 through psycopg, plain SQL |
| Page | One HTML file, no framework |
| Infrastructure | Terraform for the functions, routes, JWT authorizer and logs |
| Tests | pytest against a real PostgreSQL: dates, roles, rejected rows, the reply check |

## Run it

Needs Python 3.11 and an empty PostgreSQL database whose user is a superuser. Starting the app and running the tests both rebuild the `ref` and `approved` schemas.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost:5432/drugs
pytest
python -m drugref   # http://localhost:8080
```

The `Dockerfile` builds an image that starts its own PostgreSQL.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key or a model name. Without it, or when the call fails, the fixed sentence is used.
- **Privacy:** questions are not stored. With a model connected, the question, the record the caller may see and a random visitor id are sent to it.
- **Logs:** one JSON line per request with the id, handler, role, status and time.
- **Limits:** a request body over 4,096 bytes is refused, and a question is cut at 300 characters.
- **Sign-in:** the selector sends demo tokens, so it shows the roles and protects nothing. The Terraform expects a real token issuer.
- **Data:** five drugs and four price files, loaded again at each start.
- **Not included:** the Terraform in `infra/main.tf` has not been applied, no step builds its package, and there are no schema migrations.
