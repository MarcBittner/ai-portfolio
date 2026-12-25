# Robot recording ingest desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://robot-recording-ingest-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A robot's sensors each record time and units their own way, so loading a customer's files onto one
timeline goes wrong quietly. This app profiles the files, says what will break, plans the import and
drafts the questions to ask the customer.

**Live demo: [robot-recording-ingest-desk.demo.tanglement.ai](https://robot-recording-ingest-desk.demo.tanglement.ai)**

The data is invented: one robot, with faults planted on purpose.

![Profiles of five sensor files with the faults found in each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-recording-ingest-desk/docs/main.webp)

## Try it

1. Press **Analyze customer bundle**. Each file gets a card with the faults found in it.
2. The wheel odometry file counts from robot boot with no clock time, so it is blocked. Press **Assume odometry starts with the arm log**. It is unblocked and marked ASSUMED.
3. Read the logging plan, the generated script and the dry run.
4. Press **Draft discovery questions**. Each question is labelled model or template.
5. Press **Run eval**, or edit the sample in the paste box and press **Analyze pasted file**.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Streams | Timestamp column, unit, rate and faults, where they can be read |
| Logging plan and script | The plan as paths and data types, and Python text for the Rerun SDK |
| Dry run | A trial of the plan, with counts of values logged, repeats dropped and blank cells skipped |
| Discovery questions | Template questions for the findings, and model drafts for the first three |
| Back to the product team | Findings grouped by kind, with the files affected |

## How the AI is kept honest

- **Code finds the faults.** Rates, gaps, spikes, order and repeats come from plain code.
- **A column name from the model is limited to a list.** When rules cannot place a numeric column, the model is asked for one word, and the first word of its reply must be on the list. A listed word can still be wrong.
- **A drafted question has a shape.** It must be one line, end with a question mark, run to 40 words at most and match the file or column name as plain text. The match is crude, and whether it is a good question is not checked.
- **The assumed start is marked.** The plan marks the assumed odometry start ASSUMED. It is a question for the customer, not a fact.
- **The eval says what it misses.** A planted gap of two samples is under the gap threshold and is reported as missed.

![The logging plan and dry run after the assumed start time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-recording-ingest-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> N[analyze.py]
  N --> P[profile.py: parse and find faults]
  N --> L[plan.py: plan, script, dry run]
  N -->|optional| M[llm.py: model gateway]
  A --> E[evaluate.py: hand-written cases]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Parsing | The csv, json and datetime modules |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8060.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/python -m ingestdesk.evaluate
.venv/bin/uvicorn ingestdesk.api:app --port 8060
```

Set `LLM_GATEWAY_URL` to turn the model on.

## Technical details

- **Time:** the unit of an epoch timestamp is taken from its size, and a name ending in `_s`, `_ms`, `_us` or `_ns` that disagrees is reported.
- **Faults:** a gap is more than 3.5 median intervals. Spikes are judged against the median deviation, on columns of 50 values or more, so a column of mostly identical values reports none.
- **Script:** it is Python text that calls a `load` function you supply and is not run against the real SDK.
- **API:** `GET /health`, `/api/bundle` and `/api/eval`, `POST /api/analyze` and `/api/questions`.
- **Privacy:** there is no database and no sign-in.
- **Not included:** MCAP or ROS bag files, images, and clock synchronisation.
