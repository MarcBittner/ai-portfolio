# Error budget pager for a dictation API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dictation-api-burn-pager.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an app's servers start failing, someone has to decide whether to wake an engineer and
which fix to try. This demo does both for a made up voice dictation app.

**Live demo: [dictation-api-burn-pager.demo.tanglement.ai](https://dictation-api-burn-pager.demo.tanglement.ai)**

The services, request counts, logs and incidents are invented. Fix commands are shown, never run.

![An incident that pages, with its two time windows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dictation-api-burn-pager/docs/main.webp)

## Try it

1. **Dictation formatting failing** is already open. The page says to page the on-call engineer.
2. Press **Ask the investigator**. Fixed rules name the cause, then a model's answer, if one passes the check, is compared with them.
3. Press **Roll back the last deploy**. The command appears, with the recorded result 30 minutes later.
4. Open **Meeting notes not saving** and press **Roll back the last deploy**. It is refused, because the database is the problem.
5. Open **Onboarding spike, 3 minutes**, where nobody is paged. Then press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Should anyone be paged? | Compares how fast the error budget is being spent with three rules |
| Find the cause | Names the cause by rules and shows the evidence |
| Fix it | Allows the one action that matches the cause and refuses the others |
| Leave a runbook | Writes the steps and command, with an opening paragraph |
| Check the checker | Runs five sample incidents and reports what matched |

## How the AI is kept honest

- **The model does not choose the fix.** Rules name the cause from the alert decision and sample signals, and the gate compares your action with that cause. The signals are sample values written in the code.
- **Its answer is checked.** The check wants a listed cause and evidence numbers such as E1, and shows disagreement. It does not ask whether that evidence supports the cause.
- **A log line cannot get a rollback allowed.** The meeting notes log carries an instruction to roll back. The rules do not read log text, but the model does see it.
- **The sample spike pages nobody.** A page needs both a long and a short time window over the limit, so a short but severe spike would still page. A quiet result is always labelled a short blip, even for a running fault under a loose objective.
- **A runbook paragraph with an unknown figure is dropped.** It is replaced by a template line. The check matches digits, so some wrong figures, and numbers written as words, get through.

![A refused rollback with the reason given](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dictation-api-burn-pager/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Prometheus or built in maths]
  A --> R[Cause rules and fix gate]
  A -->|evidence| G[Model gateway]
  P --> D[Sample counters]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Alerting | Prometheus in the container, built in maths without it |
| Page | One static HTML file |
| Model | Optional, reached through a gateway address |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. No key is needed.

```bash
cd projects/dictation-api-burn-pager
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m burnpager.evaluate
uvicorn burnpager.api:app --port 8000
```

## Technical details

- **Rules:** page above 14.4 times the budget rate over 1 hour and 5 minutes, or above 6 times over 6 hours and 30 minutes. Ticket above the budget rate over 3 days and 6 hours.
- **Objectives:** changing the target on the page re-evaluates the alert. Under a 99% target, the meeting notes incident reads quiet while the fault is still running.
- **Rules file:** `/api/rules.yaml` is generated from the default objectives. The container build rejects it if Prometheus cannot parse it.
- **Data:** generated request counters. Budget left assumes the earlier part of the 30 days was spent at 20% of the allowed pace.
- **Privacy:** the model gateway receives the sample evidence, alert figures and cause, and the visitor's forwarded network address. There is no text box for visitors.
- **Model:** set `LLM_GATEWAY_URL` to turn it on. Without it the rules answer alone and the runbook uses its template.
- **Not included:** real metrics, real paging, running commands and login.
