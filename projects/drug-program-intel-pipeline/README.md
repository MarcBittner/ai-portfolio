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
names that change. This app reads those records and builds a table of competing drugs, with their sources.

**Live demo: [drug-program-intel-pipeline-demo.tanglement.dev](https://drug-program-intel-pipeline-demo.tanglement.dev)**

All records, companies and drugs are invented.

![The table of competitor drugs for one disease](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-program-intel-pipeline/docs/main.webp)

## Try it

1. Press **Reset sample data**. The **Obesity** tab lists three drugs, and one is still called QBX-210.
2. Press **Run this week's feed** and wait until **Last pipeline run** says "published". QBX-210 is now vexaglutide, under the company that bought its maker. **What changed** lists new drugs and changes of stage, name and owner, and one record is under **Set aside for a person to read**.
3. Press "Show 2" on the vexaglutide row. Both source records open with the matching words highlighted.
4. Press **Draft client briefing**. The line under the text says whether a model or the table wrote it.
5. Press **Run a broken feed**. These records are error pages, so the run is marked "blocked" and the table stays as it was.

## What it does

| Part | What it does |
|---|---|
| Competitor drug landscape | One table per disease: drug, company, target, stage and sources |
| Where a drug comes from | Shows the drug's own records and who read each one |
| Draft client briefing | Writes a short text from the table |
| Last pipeline run | Lists the steps, the checks and the changes of the latest run |

## How the AI is kept honest

- **Names the model reads must be in the record.** Code looks in the source text for the drug and company names it returns, and does not keep an answer that fails. The check does not test roles: buyer and bought company swapped would pass. A reply of an unexpected shape can fail the whole run.
- **A record that neither can read goes to a person.** It adds no row, and after a published run it is listed with the reason. No button corrects it yet.
- **A run can block a feed before it reaches the table.** It is blocked if more than 40% of its records are unreadable. Two bad records in five still pass, and a phase that moves backwards only gives a warning.
- **The briefing is checked against the table.** A draft is replaced by plain text built from the rows if a drug's name appears nowhere in it, or if it holds the main name of a drug found only in another table. A wrong phase or other added wording, such as a price, can get through.
- **It works with no model.** The rules then do the reading and the table writes the briefing, and the page says so.

![A weekly run: its steps, its checks and what changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drug-program-intel-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Source records] --> M[Model reads]
  F -->|no gateway| R
  M --> V{Words in the record?}
  V -->|no: one retry| M
  V -->|still no| R[Rules read]
  V -->|yes| G[Merge names and owners]
  R --> G
  R -->|cannot read| H[Set aside]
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
| Schedule | An untested Airflow file, `dags/drug_program_intel.py`, calling the same steps |
| Tests | pytest with a real Postgres, and Vitest for the highlighting |

## Run it

Needs Python 3.11, Node 22 and a UTF-8 Postgres database. The app and its tests drop and rebuild its four tables.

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

- **Privacy:** there is no sign-in, and visitors share one set of data. With a gateway set, record text and table rows can be sent to the model.
- **Merging:** records that share a code name or drug name become one row for each disease.
- **Tests:** they use stand-in model answers, not a real model.
- **Not included:** fetching from real sources and schema migrations.
