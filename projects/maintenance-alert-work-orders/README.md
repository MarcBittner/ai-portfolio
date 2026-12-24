# Maintenance Alert Work Orders

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maintenance-alert-work-orders-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A maintenance team wants to hear about a failing pump before it stops, and to get a work order
it can trust. This app watches sensor readings, drafts the work order from past repairs, and
blocks a new model version that would do worse than the one in use.

**Live demo: [maintenance-alert-work-orders-demo.tanglement.dev](https://maintenance-alert-work-orders-demo.tanglement.dev)**

All machines, readings and work orders are invented.

![Machine list with five alerts, the sensor charts of a pump and its drafted work order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-alert-work-orders/docs/main.webp)

## Try it

1. Press **Reset sample data** to start clean. The banner says version v1 raises 0 alerts on 8 machines. Under **Release check** keep candidate v2 and press **Run release check**. Each row reads **Pass**.
2. Press the promote button for v2 below the table. Five machines now show **Alert**.
3. With P-104 selected, press **Draft work order**. You see the likely cause, the steps, the parts and the past work order they came from.
4. Under **What was really wrong?** choose **Shaft misalignment** and press **Reject**. The **In production** table counts the rejection, and your correction joins the test cases.
5. Choose candidate v3 and press **Run release check**. It fails on **Right past job in top 4**. Candidate v4 fails on **Healthy machines left alone**. Neither gets a promote button.

## What it does

| Part | What it does |
|---|---|
| Machines | Eight machines with their readings, the change against normal, and the alert |
| Draft work order | Cause, priority, steps, parts and hours, with the past job behind them |
| Release check | Scores a new version against the current one on labelled cases |
| In production | Drafts per version, approved and rejected, and the median draft time |

## How the AI is kept honest

- **A new version has to pass a test before it goes live.** Both versions run on the same 90 labelled cases, and the server repeats the check when you promote. Limit: a measure may drop by up to one point, and a correction from a technician is taken as true without a second look.
- **A change that sounds better can lose.** Version v3 adds a second search method. It finds the right past job in 83% of the fault cases, against 98% before, so it is blocked. Limit: the test cases come from the same generator as the training cases, so the scores say nothing about a real plant.
- **Steps and parts are copied, not written by a model.** They come from a past work order on the same kind of machine with the same cause. Limit: if none is found, the draft falls back to two general steps and proposes no parts.
- **The model may only reword the summary.** Its reply must be the required JSON, cite the work orders it was given, and contain no new number. If it fails, the summary stays as it was and the page says why. Limit: a number in words, such as "ninety percent", is not caught.
- **Each machine is compared with its own normal.** The last day is set against its first two weeks, so a compressor that runs warm stays quiet. Limit: a machine that was already failing in those two weeks looks normal.

![Eight machines with their readings and how far each moved from its normal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-alert-work-orders/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A -->|baselines and text search in SQL| D[(PostgreSQL)]
  A --> C[Classifier in NumPy] --> W[Work order draft]
  D --> W
  W -->|summary only| M[Chat endpoint, optional] --> K[Reply check] --> W
  G[Release check] -->|labelled cases| D
  A --> G
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Data | PostgreSQL 15 through psycopg, with its full-text search |
| Model | A softmax regression in NumPy, trained when it is first used |
| Tests | pytest against a real PostgreSQL, Vitest for number formatting |

## Run it

Needs Python 3.11, Node 22 and an empty PostgreSQL database. Starting the app and running the tests both rebuild its tables.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
export DATABASE_URL=postgresql://user:password@localhost:5432/alerts
pytest
python -m alertdesk   # http://localhost:8080
```

The `Dockerfile` builds an image that starts its own PostgreSQL.

## Technical details

- **Privacy:** there is no sign-in. Everyone on the same copy shares one set of data, and **Reset sample data** clears it for everyone.
- **Alerts:** v2 alerts when the median of the last 24 hours moves past a limit for vibration, temperature or current.
- **Search in v3:** weighted three-letter pieces of words, merged with the full-text rank. It is not a neural embedding.
- **Model endpoint:** set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key or a model name. Without it, **Rewrite summary with AI** keeps the template and says so.
- **Data:** three weeks of hourly readings per machine, from a seeded generator.
- **Not included:** a live sensor feed, a link to a maintenance system, and sign-in.
