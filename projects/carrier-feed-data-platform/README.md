# Carrier Feed Data Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://carrier-feed-data-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A health benefits data team gets eligibility and claims files from many carriers, with differing
columns, delimiters and date formats. This app treats each carrier as configuration: it checks
a file, loads it, tests the result and raises alerts.

**Live demo: [carrier-feed-data-platform-demo.tanglement.dev](https://carrier-feed-data-platform-demo.tanglement.dev)**

All people, claims and files are made up.

![Incoming carrier files with the result of a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-feed-data-platform/docs/main.webp)

## Try it

1. Press **Reset**, then **Run** on `northwind_elig_20261215.txt` and on `bluepeak_members_20261215.csv`. Both read "success", despite different delimiters and date formats.
2. Run `summit_claims_20261215.csv`. It loads with a "warning", and the summary table shows 3 claims as no_member.
3. Run the three files dated 20261216. A renamed column, too many bad rows and missing procedure codes each hold a file back, with a plain summary.
4. Run `northwind_elig_20261217.txt`. Its 12 rows load, and a volume-drop alert fires.
5. Press **Classify** on `partner_drop_8841.dat` to see it read as claims with confidence 0.86. Then press **northwind** to read that feed's configuration and generated infrastructure.

## What it does

| Part | What it does |
|---|---|
| Incoming files | Classifies a built-in sample file, or runs one that has a feed |
| SQL models and tests | Shows the models in build order, their tests and the claims summary |
| Feed as configuration | Shows a feed's settings, a generated workflow definition and Terraform |
| Observability as code | Lists the alert rules and the history of runs |

## Why it is built this way

- **A carrier is described by one configuration entry.** It names the columns, delimiter, date format and bad-row limit. Limit: the entry sits in a Python file, a new carrier also needs a volume history, and only eligibility and claims layouts exist.
- **The file is checked before it is loaded.** A missing column, or more than 2% bad rows, holds it back. Limit: extra columns are accepted, a file under the limit loads without its bad rows, and a header failure raises no alert.
- **A load far below the recent average is flagged, not stopped.** Limit: the 12-row file still replaces that carrier's roster.
- **Model tests run after each load.** A failure marks the run "warning" and names a failing test. Limit: the loaded rows stay.
- **No language model is called.** Classification counts words in the header and summaries are templates. Limit: there is no review queue.

![A claims run that loaded with a failed model test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-feed-data-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Feed settings and sample files] --> C[Contract check]
  A --> C
  C --> D[(SQLite in memory)]
  D --> M[SQL models and tests]
  C --> R[Alert rules]
  M --> R
  A --> I[Infrastructure text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory |
| Models | SQL files that name the models they depend on, built as views by a small runner |
| Page | One HTML file with inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/carrier-feed-data-platform
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn cfp.api:app --port 8080
```

## Technical details

- **Privacy:** there is no upload and no sign-in. You choose among built-in files. The warehouse is shared by all visitors and is lost on restart.
- **Reloading:** a file that loads replaces the earlier rows for that carrier.
- **Alerts:** volume below half of a smoothed average, more than 2% bad rows, a failed model test, or a run over 5 seconds.
- **Infrastructure:** the workflow definition and Terraform are text built from the feed settings. Nothing is applied. The Terraform points to a module that is not in this folder, and its volume alarm has a threshold of 0, so it would not fire.
- **Data:** sample files are built into the code and are the same on every start.
- **Tests:** they include a clean load, the model tests, contract failures, the volume alert, classification and the generated files.
- **Not included:** file upload, a cloud account, a scheduler and a model connection.
