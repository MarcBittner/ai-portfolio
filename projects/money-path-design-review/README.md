# A design review for a change to a service that moves money

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team wants to change how it takes premiums or pays claims, and a mistake there can charge or pay
twice. This app compares the design options, lists what is missing from the chosen one, checks the
work against the deadline and writes the decision record.

There is no public demo: run it on your own machine. The designs and figures are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-path-design-review/docs/main.webp)

## Try it

Start it as shown under Run it, then open http://127.0.0.1:8040.

1. The premium ledger design is loaded, and **Review this design** runs it again. The sharded option fails a gate: a retry can post twice.
2. Set the scalability slider to 5 and the other sliders to 0. The event-sourced option moves to first place. The sharded one stays below both eligible options.
3. Choose the claims payout design, then "chosen: batch-rerun". The verdict is reject: 150 transactions a second is below the target of 300, and a retry can post twice.
4. Press **Phrase the rationale**. Without a gateway, the label says the built-in text was used.

## What it does

| Part | What it does |
|---|---|
| Pick a design | Two sample designs and the option the team chose |
| Weigh the trade-offs | Five sliders, a ranked table and the gates each option fails |
| Gaps | Missing testing, security, observability and rollout practices, with a fix and days of work |
| Execution plan | The gaps grouped in phases, against the days before the deadline |
| Decision record | Verdict, options, conditions and plan as text |

## How the AI is kept honest

- **Code decides, the model only words it.** Scores, gates, gaps, plan and verdict are computed without a model. Limit: the inputs for each option are written by hand and are not checked against any system.
- **A gate beats the weights.** An option that is too slow for the target, can post twice on retry or costs over 1.5 times the budget ranks below the eligible ones. Limit: there are three gates, and no others.
- **A model reply is screened for new numbers.** It is dropped when it has a run of digits that the computed facts do not have. Limit: a new number built from whole runs already in the facts passes, and words are not checked.
- **It runs without a model.** The built-in text states the computed facts. Limit: it is one plain line, not an argument.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-path-design-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> E[Scores, gates, gaps, plan, verdict]
  E --> D[Decision record]
  A --> R[Rationale]
  E --> R
  R --> G[Model gateway, optional]
  G --> C[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with its own script |
| Rationale | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later with venv.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
# export LLM_GATEWAY_URL=http://your-gateway   (optional)
uvicorn mpdr.api:app --port 8040
```

## Technical details

- **Input:** a target in transactions a second, a budget, a deadline in weeks, the chosen option and the options. Each option lists components, capacity, monthly cost, four safety properties and eight practices.
- **Scores:** speed, scalability, reliability, cost and maintainability, each from 0 to 100, combined with the slider weights.
- **Plan:** a week counts as 5 working days. It adds up the days for the findings, not the work of building the design.
- **Your own design:** `POST /api/review` accepts one as JSON with up to 12 options. The page offers only the two samples.
- **Other routes:** `GET /health`, `GET /api/meta` and `POST /api/rationale`.
- **Not included:** saving reviews, sign-in, or reading a real system.
