# Product feed pipeline

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

An online shop keeps its products in one untidy sheet, and each shopping channel rejects rows
that break its rules. This app checks each product against three rule sets, fixes what code can,
asks for proposals where it cannot, and holds what still fails.

No public demo is running. **Run it** below starts it on your machine.

The shop and its products are invented.

![The five pipeline steps and the outcome for each channel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-feed-channel-pipeline/docs/main.webp)

## Try it

1. Start the app as under **Run it**, then press **1. Run the pipeline (no AI)**. Each channel shows how many items are clean, fixed or held.
2. Press the row RGL-0005, a title stuffed with sales words. Code removes some of them. Channel C still holds it because the title is too long.
3. Press **2. Run with AI repair**. With no model connected, the built-in rules answer. Open RGL-0007: the category proposal "505" is accepted.
4. Look at RGL-0008, a bad barcode, and RGL-0009, a picture link without https. Both stay held on each channel.
5. Press **3. Run the eval**. The gate meets thirteen good and bad proposals and the table shows each verdict.

## What it does

| Part | What it does |
|---|---|
| Pipeline steps | Raw feed, products, validated, repaired and delivered, with row counts and times |
| Outcome per channel | Clean, fixed and held counts for three channels |
| Items | For each product, the rules broken, the fixes and the proposals |
| What was sent | The tab-separated feed for each channel |
| Eval | The gate cases, the category rules and a whole run without a model |

## How the AI is kept honest

- **A proposal is checked by code before it is used.** Model and built-in proposals go through the same gate. Limit: a category only has to be in the list, not be the right one.
- **Only title, description and category can be proposed.** A proposal for price or a link is turned down. Limit: code fixes to price and availability happen separately.
- **A proposed title keeps the brand and uses the original words.** It must also fit the channel's length. Limit: words may be reordered or repeated, which can change the meaning.
- **A held item is not sent to that channel.** Limit: the three rule sets are simplified and are not copied from a live specification.

![The evidence for one product, with its proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-feed-channel-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[CSV feed] --> D[(DuckDB tables)]
  D --> V[Channel rules]
  V --> C[Code fixes]
  C --> P[Model or built-in proposal]
  P --> G[Gate]
  G --> O[Send or hold]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, Django 5, gunicorn |
| Data | DuckDB in memory, rebuilt on each run |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Page | One HTML file, no build step |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m feedpipe.evaluate
gunicorn feedpipe.site:application --bind 127.0.0.1:8080
```

Then open http://localhost:8080.

## Technical details

- **Code fixes:** price format, availability value, titles in all capitals and some sales words. Removing words can leave an awkward title.
- **Description checks:** 20 to 300 characters, no number the item does not have, no sales or instruction wording, and only words from the item or a short filler list.
- **Model limits:** up to 10 jobs per run, three at a time. Jobs past 10 get no proposal. A rate-limited call is retried.
- **Input:** a CSV with an `id` header and at most 40 rows. A repeated id is dropped.
- **Privacy:** there is no sign-in and no stored state.
- **Not included:** a connection to a real shop or channel.
