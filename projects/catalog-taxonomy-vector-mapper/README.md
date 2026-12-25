# Catalog Taxonomy Vector Mapper

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://catalog-taxonomy-vector-mapper-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A shop's product list has to be sorted into categories and cleaned up before a sales
channel will take it. This app suggests categories, fixes some faults in code, can ask a
model for others, and holds back what still breaks a rule.

**Live demo: [catalog-taxonomy-vector-mapper-demo.tanglement.ai](https://catalog-taxonomy-vector-mapper-demo.tanglement.ai)**

The shop and its products are invented.

![Pipeline steps and the outcome per channel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-taxonomy-vector-mapper/docs/main.webp)

## Try it

1. Press **Find category** with the filled-in search. You see five nearest categories with scores, headphones first.
2. Press **1. Run the pipeline (no AI)**. Seven steps each show a count, then each item gets a result for three channels.
3. Click the row RGL-0016, a running shoe filed as a hiking boot. It is marked for review and its category is not changed.
4. Press **2. Run with AI repair**, then click RGL-0007. You see the proposed category and whether it was accepted.
5. Press **3. Run the eval** to see the proposals the checks accept and reject.

## What it does

| Part | What it does |
|---|---|
| Map a product | Ranks 27 categories against typed English product words |
| Run the pipeline | Loads the feed, maps, checks, repairs and filters it |
| Item rows | Show the faults, fixes and proposals for one item |
| What was sent | Shows the outgoing lines for each channel |
| Run the eval | Runs fixed proposals, labelled items and the whole feed |

## How the AI is kept honest

- **A model may propose a title, a description or a category.** Code checks the value: a title is checked for the brand and for new words, and a model's category must be one of the five retrieved. Limit: the checks compare text, not meaning, and the new-word check sees only English letters and digits. A description giving the weight as the fill passes.
- **A held item is left out of the outgoing feed.** An item is held for a channel while a rule still fails. Limit: the three channel rule sets are simplified and made up.
- **A clear disagreement with a known feed category is flagged, not changed.** The top score must pass a minimum and lead the next one. Limit: a high score can be wrong, and "garden hose" lands in skin care.

![An item with a proposal and the check result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-taxonomy-vector-mapper/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Django app]
  A --> P[Pipeline]
  P --> D[(DuckDB in memory)]
  P --> C[Channel rules and code fixes]
  C -.->|item text| M[Optional model]
  M --> G[Proposal checks]
  G --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, Django, gunicorn, pydantic |
| Tables and search | DuckDB with hashed word vectors |
| Page | One HTML file with inline script |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/catalog-taxonomy-vector-mapper
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m catalogmap.evaluate
.venv/bin/gunicorn catalogmap.site:application --bind 127.0.0.1:8080 --timeout 120
```

Set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` to use a model.

## Technical details

- **Privacy:** there is no sign-in and no saved data. In an AI repair run with a model set, the text of items needing a value and the visitor's address are sent to it.
- **Input:** an edited feed may hold up to 40 rows.
- **Model jobs:** a run takes on at most ten item fields.
- **Vectors:** they are built from words and letter groups, with no trained model.
- **Sample:** 17 rows, one of them a repeated id.
- **Not included:** real channel specifications, sending to a channel and saved review decisions.
