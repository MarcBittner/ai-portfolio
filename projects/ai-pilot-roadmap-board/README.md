# AI pilot roadmap board

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Departments each run their own AI pilots, and a leadership team has to decide which to fund and in
what order. This board shows what each pilot still lacks, what fits the budget and who needs training.

This demo is not hosted; run it on your own machine. The company, its pilots and its numbers are invented.

![Success metrics and the gate table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-roadmap-board/docs/main.webp)

## Try it

1. Open the page. Seven pilots are listed with a gate verdict and a next step.
2. Press **Fix the gaps for Renewal risk summaries**. Its data is marked classified and reviewed, and it enters the roadmap.
3. Set the budget box to 100 and press **Update**. Pilots that no longer fit move to the deferred list with the reason.
4. Scroll to the enablement plan to see which departments are to be taught first.

## What it does

| Part | What it does |
|---|---|
| Company success metrics | Pilot count, average progress of measured pilots, and value |
| Approval gates and next step per pilot | Verdict, missing items, progress and next step |
| Prioritized roadmap | Quarters under the budget, and deferred pilots with the reason |
| Enablement plan | Departments ordered by training priority |

## Why it is built this way

- **Gates ask for evidence.** A named owner, a success metric and classified data are required for a cleared verdict. The limit: each gate is a yes or no typed into the sample data.
- **Personal data and human review are conditions.** Missing only these gives a conditional verdict. The limit: a conditional pilot can still be told to move to production.
- **The order is a written rule.** The roadmap considers cleared pilots first, then ranks by a score: value minus cost, then divided by effort. The limit: value, cost and effort are estimates given as input.
- **No model is used.** Verdicts, scores and quarters are computed by code.

![The roadmap after the gaps are fixed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-roadmap-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[(Sample pilots in code)] --> E[Gate, stage and roadmap rules]
  A --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Sample data in code, no database |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn roadmap.api:app --port 8080
```

## Technical details

- **Stage rule:** progress to target is rounded to two places. A running pilot that passes the hard gates moves to production from 0.8, keeps piloting from 0.4, and otherwise stops or is redesigned. One that fails a hard gate is paused. A live system scales from 1.0.
- **Roadmap:** at most three pilots per quarter. A pilot not yet in production is deferred when it needs data, is over the budget or is stopped by the stage rule.
- **Budget:** the default is 900 thousand dollars. The server keeps a whole number between 0 and 5000 thousand.
- **What-if:** the fix button recomputes on a copy and saves nothing.
- **API:** the page uses `GET /api/board` and `POST /api/what-if`.
- **Not included:** adding or editing pilots, sign-in and storage.
