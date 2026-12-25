# Rate atlas: compare hospital prices

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rate-atlas.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Hospitals publish price files in different layouts, so comparing what one procedure costs is slow
work. This app turns the files into one table and shows the price of a procedure across hospitals
and insurers.

**Live demo: [rate-atlas.demo.tanglement.ai](https://rate-atlas.demo.tanglement.ai)**

The hospitals and prices are invented.

![Prices for one procedure across hospitals and insurers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rate-atlas/docs/main.webp)

## Try it

1. Press **Office visit (99213)**. The cards show a lowest price of $92.40, a median of $133.25 and a highest of $151.00.
2. Pick code 70450 in the list and press **Compare →**. The prices run from $488.00 to $1,950.00.
3. Read **Rate outliers**. It lists one flagged price, an office visit at $92.40.
4. Press **Load bundled unknown-format sample**, then **Map & ingest →**. You see which column went to which field and how many rows loaded. A small model can drop a needed column, and then no rows load.

## What it does

| Part | What it does |
|---|---|
| Compare | Lowest, median, highest, spread and each quote for one code |
| Rate outliers | Prices flagged by distance from the average for their code |
| Sources | A list of the sources loaded |
| Unknown-format file | Maps the columns of a new layout and loads rows from it |
| Engine diagnostics | Which provider mapped the columns, and a benchmark across modes |

## How the AI is kept honest

- **The model names fields, not values.** Its answer can only assign the seven known field names to columns, and code builds the rows, filling some blanks with defaults. Limit: a wrong or missing assignment is not caught, and a comma used as a decimal point is read wrongly.
- **A model is optional.** With no provider reachable, a table of column synonyms does the mapping, and it scores 1.0 on its small labelled set. Limit: the set and the table were written together.
- **Outliers are arithmetic.** On the sample data, a price 2.0 standard deviations or more from its code's average is flagged. Limit: codes with few prices cannot reach that line, and two similar high prices can hide each other.
- **Three layouts, one record.** Nested JSON, flat JSON and pipe-separated text each have a reader that gives the same seven fields. Limit: these readers are written for the three sample shapes.

![The column mapping proposed for an unknown file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rate-atlas/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three price files] --> N[Layout readers]
  U[Unknown file] --> M[Model or synonym table]
  M --> C[Apply mapping in code]
  N --> D[(SQLite in memory)]
  C --> D
  D --> A[FastAPI: compare and outliers]
  A --> P[Web page]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Store | SQLite in memory |
| Model | Optional: a gateway, hosted services with a key, or Ollama |
| Page | One HTML file with a script |
| Tests | pytest and a mapping evaluation |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8014.

## Technical details

**Data.** Three invented hospital files are built in `src/rate_atlas/data.py` and loaded at start. A button fills in a short sample in another layout for you to map.

**What leaves the server.** With a model provider, mapping sends the column names and the first three rows to each provider it tries.

**Shared store.** Rows you load join one table shared by everyone on that server process. A health check, which each page load makes, rebuilds it from the sample files, so loaded rows do not last. There is no sign-in, so do not paste real data.

**Outlier setting.** The threshold can be changed in the page's settings.

**Tests.** The pytest suite covers the readers, mapping, outliers, the store and the API. Live checks run with `./run.sh smoke`.

**Not included.** Real published price files, saved data, user accounts and a database server.
