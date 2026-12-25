# Customer deployment workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deployment-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer rolling a software product out at a customer has to keep promises, rules and
failures straight across many calls. This app turns call notes and sample events into a plan,
a checked intake setup, a list of what has drifted and a cause for failing deliveries.

**Live demo: [deployment-tracker.demo.tanglement.ai](https://deployment-tracker.demo.tanglement.ai)**

The customers, notes, samples and logs are invented.

![A customer's tasks and risks, each tied to a call note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fde-deployment-tracker/docs/main.webp)

## Try it

1. Press **1. Alder: a clean rollout**. The notes become tasks with owners, some with dates, and risks that quote a sentence. The configuration reads READY.
2. Press **2. Cinder: deliveries are failing**. It reads blocked because 60% of 20 recorded deliveries succeeded. The diagnosis says a signing secret rotated, lists log lines and links call note C4.
3. Press **3. Brightwave: what has drifted?** You see a new uptime demand, an overdue promise, a wrong region and an unmasked email field.
4. Press **4. Playbooks across customers**. Topics found in the notes of two or more customers become checklists.
5. Press **5. Show the eval**. The gate reads PASS, with the known misses listed.

## What it does

| Part | What it does |
|---|---|
| Customer call notes | Shows the notes for one of three customers |
| Plan and risks | Tasks with owner, state and any "by" date from the note, and ranked risks |
| Drift and questions not yet asked | Compares plan, promises and the deployed setup |
| Intake configuration | Builds a field mapping and settings |
| Diagnose failing deliveries | Matches log lines against known failures; you can paste your own |
| Playbooks mined from all customers | Checklists for repeated topics |
| Eval | Fixed labelled cases and their misses |

## How the AI is kept honest

- **Code decides ready and cause.** Fixed rules set them. A model can add note items, and its diagnosis wording is kept only if it contains the cause's keyword. The limit: a sentence with that word can still say the wrong thing.
- **A model item needs a real sentence.** Its quote must be a whole sentence of the cited note, under a known topic. The limit: that does not show the topic is right, and added items can change tasks and risks.
- **READY means the listed checks passed.** They include timestamps and recorded deliveries. The limit: open blockers are not checked, so Brightwave reads READY while legal sign-off is pending.
- **A named fault needs a matching pattern.** The limit: "500 internal error after 250 ms" reads as healthy, and "order 429 shipped" as a rate limit.

![A blocked configuration with the failing check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fde-deployment-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[api.py: FastAPI]
  D[data.py: invented customers] --> A
  A --> X[extract.py: notes to items]
  A --> P[plan.py and drift.py]
  A --> I[integrate.py: build and check]
  A --> G[diagnose.py]
  A --> Y[playbook.py]
  X -->|optional| L[llm.py]
  G -->|optional| L
  L --> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Python objects in memory |
| Tests | pytest, plus an offline eval |
| Container | A Dockerfile that runs the server |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://127.0.0.1:8022.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Extraction:** patterns find ten topics in each sentence, then classify it as blocker, commitment, requirement or context.
- **Delivery check:** at least 5 recorded deliveries, and 95% of them successful. Text you paste does not change this check.
- **Drift:** dates are compared with the fixed day 2026-12-01.
- **Eval:** 25 labelled sentences, 14 logs and 13 configuration cases. One blocker sentence and one "token expired" log are missed. The cases were written alongside the rules, so it is a regression check, not a benchmark.
- **Model:** set `LLM_GATEWAY_URL` to enable the checkbox. The notes go to the model, and for a diagnosis up to three matching log lines, including pasted ones, with a visitor value in a header. A refused connection or HTTP error leaves the built-in text; a reply in an unexpected shape can make the request fail.
- **Privacy:** there is no sign-in. A pasted log is sent to the server.
- **Not included:** real integrations, stored data, or sending anything to a customer.
