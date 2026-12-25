# Project margin reconciliation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://project-margin-reconciliation.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A design firm reports margin by project each month, and the report is not trusted until it
matches the general ledger. This app shows the gap, names the rows behind it, lets you correct
them and then rebuilds the report.

**Live demo: [project-margin-reconciliation.demo.tanglement.ai](https://project-margin-reconciliation.demo.tanglement.ai)**

The firm, projects, people and figures are invented.

![A report that does not tie, with three findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/project-margin-reconciliation/docs/main.webp)

## Try it

1. Press **Reset data**. A red line says 3 month and account lines differ from the ledger, $73,000 in total.
2. Press **Exclude batch**, then **Load accrual**, then the button "Map to WP-2104". The report figures do not move yet.
3. Press **Refresh model**. The line reads "Ties to the ledger". Bridge condition inspections goes from a margin of -$86,500 to -$39,000, with a forecast margin of -$82,000.
4. Press the project name "Bridge condition inspections" to see its amounts and hours by month.
5. Set **View as** to **Geospatial lead**. Two projects remain and the ledger check is hidden.

## What it does

| Part | What it does |
|---|---|
| Ledger status | Whether the report ties, the findings with their fix buttons and the last refresh |
| Ledger check | Report and ledger amount by month and account |
| Projects to date | Revenue, cost, margin, budget used and forecast margin for each project |
| Project by month | Amounts and hours for one project |
| Measures | Nine DAX measures read from the model files |

## Why it is built this way

- **Source rows are not edited.** A correction is its own row: an excluded batch, a code mapping or an included accrual. Limit: the page has no undo for one correction, only **Reset data**.
- **Dropped lines are counted in the all-practices view.** A refresh leaves out lines with an unknown project code and shows how many. Limit: the report stays short until the code is mapped and refreshed.
- **The database filters a practice view.** The project queries run as a role under PostgreSQL row-level security. Limit: there is no sign-in, so any visitor can choose the view or apply a fix.
- **The measures are kept as text.** The DAX sits in TMDL files that can be reviewed like code. Limit: they have not been opened in Power BI, and the figures on screen do not come from them.

![The report tying to the ledger after the corrections](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/project-margin-reconciliation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Source tables] --> E[Findings]
  E --> F[Correction rows]
  S --> R[Refresh procedure]
  F --> R
  R --> M[(Star schema)]
  M --> C[Ledger check]
  M --> V[Project views]
  G[General ledger] --> C
  G --> E
  G --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Data | PostgreSQL: staging tables, a PL/pgSQL refresh, views and row-level security |
| Model | TMDL files with DAX measures and Power Query sources |
| Page | HTML and JavaScript with no build step |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or later and an empty PostgreSQL 15 or later database. The commands were tried with a superuser login.

```bash
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m margin
```

Then open http://localhost:8080. The tests and **Reset data** drop and recreate the `src` and `model` schemas.

## Technical details

- **Findings:** a timesheet batch that repeats another, a project code not in the project list, and a manual journal in the ledger.
- **Code suggestion:** the target offered for an unknown code swaps the letters I and O for 1 and 0.
- **Cost at completion:** cost to date divided by percent complete. Forecast margin is the contract value less that.
- **Privacy:** visitors share one database.
- **Tests:** the three gaps, the fixes, some of the measure results, row-level security and column names in the model's tables.
- **Not included:** sign-in, a scheduled refresh and deployment pipelines.
