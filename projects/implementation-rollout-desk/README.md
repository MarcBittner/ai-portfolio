# Implementation Rollout Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://implementation-rollout-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Someone who sets up software for several customers at once has to know which rollout is slipping,
what was promised beyond the plan, and whether an old data file is fit to load. This app shows
all three, and drafts the update to send the customer.

**Live demo: [implementation-rollout-desk-demo.tanglement.ai](https://implementation-rollout-desk-demo.tanglement.ai)**

The customers, people and borehole records are invented. The app uses no language model.

![Portfolio of customer rollouts ranked by status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/implementation-rollout-desk/docs/main.webp)

## Try it

1. Under **Portfolio**, press **State DOT, statewide rollout**. You see its milestones, two additions beyond the standard setup, and next actions including the blocker.
2. Press **Draft customer update**. A short message to the customer's contact appears.
3. Under **Legacy data import check**, press **Load sample file**, then **Check import**. It reports 2 errors and 3 warnings, each with what to do.
4. Press **Infrastructure consultancy, 60 seats**. Its next actions say a milestone is 4 days late.

## What it does

| Part | What it does |
|---|---|
| Portfolio | Ranks the rollouts red, amber or green, with milestone progress and hours spent |
| Next actions | What to do about overdue dates, blockers, additions and fast-burning hours |
| Draft customer update | Writes a plain message from the same record |
| Legacy data import check | Reads an AGS borehole file, or a simple CSV, and lists problems |

## Why it is built this way

- **Status comes from one written rule.** Each overdue milestone scores 2. A late but finished milestone, a blocker or an addition scores 1. Both shares are rounded to whole percentages, and spending more than 15 points ahead of milestones adds 2. A score of 5 is red and 2 is amber. Milestones are counted, not weighted by size.
- **Work outside the standard setup is named.** A configured item that is not one of five standard ones is listed and raises the score. The app does not estimate its effort.
- **Each import problem comes with a fix.** The checks cover missing borehole IDs, empty final depths, reversed or unreadable layer depths, orphan layers, layers below the final depth and unknown soil codes. Repeated IDs are reported for AGS files; CSV rows with one ID are merged. Limit: overlapping layers, negative depths and a final depth that is not a number are not reported, and an empty CSV is reported as safe.
- **The customer update is built from the record.** Overdue items, blockers and additions go in. A milestone finished late is left out, and the closing recommendation is fixed text.

![The import check listing errors and warnings in the sample file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/implementation-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Sample rollouts and file in code] --> E[Rules: status, note, import check]
  A --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with inline script |
| Data | Python constants and the standard `csv` module |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
uvicorn rolldesk.api:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Privacy:** a file you paste is sent to the server, checked in memory and not saved by the app.
- **Limits:** the pasted text may be up to 200,000 characters. A passing check means the listed rules found no errors, not that the file is correct. A CSV row with fewer cells than the header, or a single CSV field over Python's size limit, can get a server error. A CSV layer row with an empty start depth is skipped. Nothing is imported anywhere.
- **Data:** four rollouts and one sample file are written into the code. Status is worked out as of a fixed date, 2026-12-15, so dates do not drift.
- **Endpoints:** `GET /` for the page, `GET /health`, `GET /api/portfolio`, `GET /api/note/{id}`, `GET /api/sample-import`, `POST /api/import-check`.
- **Tests:** `pytest -q` runs six tests. One fails as written: it expects an overdue milestone for State DOT, which the fixed date does not make overdue. The others cover the green rollout, the sample file's planted faults, a clean CSV, the note and the endpoints.
- **Not included:** editing rollouts, sending messages, a login or a database.
