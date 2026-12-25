# Checking your trade list against a broker's file

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![Polars](https://img.shields.io/badge/Polars-CD792C?logo=polars&logoColor=white)](https://pola.rs/)

Two systems should list the same trades: your own records and a broker's export with other
column names and number styles. This app lines them up, reports where they disagree and keeps a
short history of each run.

There is no hosted copy; run it on your own machine. All trades are invented.

![The run of the messy export with its column mapping and breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trade-export-reconciliation-runs/docs/main.webp)

## Try it

1. Start the app (see Run it) and open http://localhost:8080.
2. Press **Run the messy export**. You see how the broker's columns were read, the count of each kind of break and a run note.
3. Press **Run after the format changed**. The broker now sends settlement dates and prices in cents. The run is marked blocked and says why.
4. Press **Show the eval** for precision and recall on planted breaks.
5. Press **Time 50,000 rows** to compare pandas with Polars.

## What it does

| Part | What it does |
|---|---|
| Sample runs | A messy export, and the same export after a format change |
| Column mapping | Which column and cleaning step fills each field, and the share of rows read |
| Reconciliation | Missing, duplicate and mismatched trades, with the first 15 listed |
| Run note | A short note from a model or a template |
| Run history | The last runs with status and a short hash of each file |
| Your own files | Two pasted CSV files, within size limits |

## How the AI is kept honest

- **The model proposes, code checks.** For each field it names a column and one of eight cleaning steps. The step must read 98% of rows. A field that fails falls back to a guess from the column name, if one matches. A wrong column that reads cleanly can still pass.
- **Two engines are compared.** The breaks are worked out in pandas and in Polars. If the two lists differ, the run is marked blocked. Both engines read the same cleaned rows, so a cleaning mistake passes both.
- **Doubtful runs are blocked.** The page then lists no single trades, though the API reply can still carry them.

![The changed export marked blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trade-export-reconciliation-runs/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Two CSV files] --> M[Column mapping]
  G[Model gateway, optional] -.-> M
  G -.-> N[Run note]
  K --> N
  M --> C[Clean rows]
  C --> E[pandas and Polars]
  E --> K[Gates]
  K --> P[Page, API and CLI]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Data | pandas, Polars, NumPy |
| Page | One HTML file with its script inline |
| Tests | pytest and a scored eval |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
python -m exportrecon.evaluate
uvicorn exportrecon.api:app --port 8080
```

## Technical details

- **Command line:** `python -m exportrecon blotter.csv broker.csv` prints the report. Add `--model` to ask a model for the mapping.
- **Reading values:** numbers such as $1,234.50 and (300) are read, and the sign is dropped.
- **Model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible gateway. The model is asked for the broker file's mapping and for the run note.
- **History:** the last 50 runs, held in memory and lost on restart.
- **Eval:** planted breaks on three seeds, scored without a model. It says nothing about how well a model reads an unfamiliar export.
- **Not included:** a scheduler, saved files, sign-in or real broker data.
