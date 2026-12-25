# One shopper, several records: who can marketing email?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://customer-context-layer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)

A marketing team keeps the same shopper in its CRM, email platform, order system and web
tracker under different ids, so an agent asked "who can we email?" gets it wrong. This app
joins the records into one person and lets a data steward decide the doubtful matches.

**Live demo: [customer-context-layer.demo.tanglement.ai](https://customer-context-layer.demo.tanglement.ai)**

The retailer and all its data are invented.

![An answer on raw records next to the answer on resolved people](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-context-layer/docs/main.webp)

## Try it

1. Press **High value and reachable**. The raw tables answer 0, because consent and order value sit on different records. The resolved layer gives a count and shows the SQL.
2. Under "Identity review", find the row for Priya Castellano and press **Approve**. The number of resolved people falls by one.
3. In the same table, approve the row with thomas.jr0@mail.example.net, a child who shares a parent's name. One profile now mixes two people. Press **Reset sample data**.
4. Under "Context pack an agent receives", press a name. You see masked contact details, the consent rule and the evidence for each join.
5. Under "Sync an audience to the CRM (dry run)", press **Preview sync**. People without consent are held back, and nothing is sent.

## What it does

The main page has these parts.

- **Totals:** source records, resolved people and match quality.
- **Ask the agent:** a question answered with a count, a sum or a highest value, on raw records and on resolved people.
- **Identity review:** scored matches to approve or reject, with a score setting for automatic merges.
- **Context pack:** what an agent is given about one person.
- **Audience sync:** a preview of the counts and the first rows a CRM would receive.
- **Business glossary:** each term's definition, owner and SQL.

## How the AI is kept honest

- **A model picks terms and writes no SQL.** It may choose names from a fixed glossary file, and code builds the query. Its choice is used only if its segments match those a keyword planner finds. The measure it picks is not compared.
- **Some doubtful matches wait for a person.** A shared email or phone joins records, leaving out web devices with two logins. A name and postcode likeness gets a score. The check for competing profiles misses some cases, so wrong merges can happen.
- **Consent comes from the latest record.** With no consent record the person counts as not reachable. The data is loaded once, so a later opt-out does not arrive.
- **The context pack masks contact details.** Email and phone are shortened there. The steward's review table shows full email addresses.

![The identity review table with doubtful matches](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-context-layer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[CSV seeds] --> D[dbt models] --> W[(DuckDB)]
  B[Browser page] --> A[FastAPI app]
  A --> W
  Q[Question] --> A
  A -.optional.-> M[Model gateway]
  A --> Y[Glossary file] --> W
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Uvicorn |
| Data | dbt models on DuckDB, loaded from CSV seeds |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Page | One HTML file |
| Tests | pytest, which runs the dbt build |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
export WAREHOUSE="$PWD/warehouse.duckdb"
python -m dbt.cli.main build --project-dir dbt --profiles-dir dbt
python -m ctxlayer
```

The app listens on port 8080, or on `PORT`.

## Technical details

- **Layers:** bronze seeds, silver cleaning and match scoring, gold identity and one row per person. DuckDB stands in for a cloud warehouse.
- **Refused questions:** a word list turns down some requests for contact details, forecasts and changes.
- **Shared state:** the app works on a copy of the warehouse that all visitors share. A restart or **Reset sample data** restores it.
- **Match quality:** measured against an answer key that the matching models do not read.
- **Not included:** sign-in, a real CRM or warehouse connection, and access rules inside the warehouse.
