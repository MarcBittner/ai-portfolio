# Drug Program Intelligence Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drug-program-intel-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)

A drug company's strategy team needs to know who else is working on the same disease, and how far
along they are. The facts sit in trial registries, press releases and company pages, under code
names that change. This app reads those records and keeps one row per drug, with its sources.

**Live demo: [drug-program-intel-pipeline-demo.tanglement.dev](https://drug-program-intel-pipeline-demo.tanglement.dev)**

All records, companies and drugs are invented.

![The table of competitor drugs for one disease](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-program-intel-pipeline/docs/main.webp)

## Try it

1. Press **Reset sample data**. The **Obesity** tab lists three drugs, and one is still called QBX-210.
2. Press **Run this week's feed** and wait until **Last pipeline run** says "published". QBX-210 is now vexaglutide, under the company that bought its maker. **What changed** lists each difference, and one record is under **Set aside for a person to read**.
3. Press "Show 2" on the vexaglutide row. Both source records open with the matching words highlighted.
4. Press **Draft client briefing**. The line under the text says whether a model or the table wrote it.
5. Press **Run a broken feed**. These records are error pages, so the run is marked "blocked" and the table stays as it was.

## What it does

| Part | What it does |
|---|---|
| Competitor drug landscape | One table per disease: drug, company, target, stage and sources |
| Where a drug comes from | Shows the records behind a row, who read each one, and why a model answer was dropped |
| Draft client briefing | Writes a short text from the table |
| Last pipeline run | Lists the steps, the checks and the changes of the latest run |

## How the AI is kept honest

- **What the model reads must be in the record.** Code looks for each drug, company, target, disease and phase in the source text. A failed answer gets one retry with the reason, and then plain rules read the record. The check finds the words, not their role: buyer and bought company swapped would pass.
- **A record that neither can read goes to a person.** It is listed with the reason and adds no row to the table. There is no button yet to correct it.
- **A bad feed is blocked before it is published.** The run stops if more than 40% of its records are unreadable or a drug would vanish. Two bad records in five still pass, and a phase that moves backwards only gives a warning.
- **The briefing is checked against the table.** A draft that leaves out a drug, brings in one from another table or gives a wrong phase number is replaced by a plain text built from the rows. Other added wording, such as a price, is not caught.
- **It works with no model.** The rules then do the reading and the table writes the briefing, and the page says so. The rules know the naming patterns of the sample data, so real records would need more of them.

![A weekly run: its steps, its checks and what changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-program-intel-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Source records] --> M[Model reads]
  M --> V{Words in the record?}
  V -->|no: one retry| M
  V -->|still no| R[Rules read]
  V -->|yes| G[Merge names and owners]
  R --> G
  G --> C{Run checks}
  C -->|pass| T[(Postgres table)]
  C -->|fail| B[Blocked, table unchanged]
  T --> P[React page]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.11, FastAPI |
| Reading | LangGraph for the read, check, retry and fall back loop |
| Model | Optional, through a gateway at `LLM_GATEWAY_URL` |
| Data | Postgres through psycopg |
| Schedule | An Airflow file, `dags/drug_program_intel.py`, that calls the same steps |
| Tests | pytest with a real Postgres, and Vitest for the highlighting |

## Run it

Needs Python 3.11, Node 22 and an empty Postgres database. The app drops and rebuilds its tables at each start.

```bash
cd projects/drug-program-intel-pipeline
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
export DATABASE_URL=postgresql://user:password@localhost:5432/drugs
export LLM_GATEWAY_URL=...     # optional, leave out to run on the rules
pytest
python -m drugintel            # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of data. With a gateway set, the text of each new record goes to the model.
- **Merging:** records that share a code name or drug name become one row. Ownership follows company purchases.
- **Running again:** a record that was read once is reused, so a second run of the same feed changes nothing.
- **Model outage:** if the model does not answer, the rest of that run uses the rules.
- **Schedule:** the Airflow file is not covered by the tests. The app runs the steps itself when a button is pressed.
- **Tests:** they cover the word checks, the retry, merging, a repeated run, the blocked run and the briefing check. They use stand-in model answers, not a real model.
- **Not included:** fetching from real sources, sign-in and schema migrations.
