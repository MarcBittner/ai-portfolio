# Deal Score Evidence Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deal-score-evidence-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Before a forecast call, a sales leader needs to know which promised deals are likely to close.
This app scores each deal and shows the buyer's own words behind the score, so a hopeful
note from the salesperson does not count as proof.

**Live demo: [deal-score-evidence-desk-demo.tanglement.dev](https://deal-score-evidence-desk-demo.tanglement.dev)**

All accounts, calls and closed deals are invented.

![The forecast call with a score, a chance and a risk-adjusted value per deal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deal-score-evidence-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Rep commit** shows $1,940,000, the risk-adjusted value of the same deals is $945,712, and two **Commit deals at risk** are flagged.
2. Click the fourth account in the list. Its score is 58, and **Economic buyer** is not confirmed.
3. Press **Add buyer line and rescore** with the text that is already in the box. The score becomes 61 and the quote appears next to **Economic buyer**.
4. Press **Let the agent try to change Amount**. It is refused. Open **Audit log** to see the refused write.
5. Open **Backtest** and press **Tune on earlier quarters**. The new weights rank the earlier quarters better, but the last quarter a little worse.

## Screens

| Screen | What it does |
|---|---|
| Forecast call | Open deals with score, chance and risk-adjusted value. A click opens the quotes, risks and failed record checks, and lets a person override the score with a reason |
| Backtest | Tests the weights on closed deals, next to what the salespeople had promised |
| Audit log | Score writes, refused writes, overrides and weight changes, newest first |

## How the AI is kept honest

A model is optional. Without one, fixed word patterns find the evidence.

- **A model's quote counts only if a buyer said it.** Code looks for the exact words in the buyer's lines and drops the claim if they are not there. Limit: it checks the words, not the meaning. A real quote filed under the wrong heading was accepted in a trial.
- **The scoring agent can write four score fields.** A write to amount, stage, close date or forecast is refused and logged. Limit: the customer system here is a stand-in inside the app.
- **If the model fails, the rules take over.** An error or an unreadable reply switches that deal to word patterns, and the page says so. Limit: patterns match words, so "My budget is gone, so I approve nothing." still counts as proof of a buyer with budget.
- **The last quarter is kept out of the tuning.** Weights are chosen on three earlier quarters and judged on the fourth: with the starting weights, 20 of the 22 deals it called were won, against 15 of 30 that salespeople had promised. Limit: these deals are generated, so the result says nothing about a real pipeline.

![The backtest with the held-out quarter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deal-score-evidence-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scoring: four parts]
  S --> R[Evidence reader]
  R -. optional .-> M[Model gateway]
  M -.-> V[Quote check]
  A --> C[CRM stand-in and audit log]
  A --> T[Backtest]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Model | Optional, through a chat completions gateway; default name `claude-haiku-4-5` |
| Scoring | `scoring.py` with the weights, `backtest.py` with a small logistic fit written in Python |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. The app opens on port 8080.

```bash
cd projects/deal-score-evidence-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/python -m dealdesk
```

To use a model, set `LLM_GATEWAY_URL`, `LLM_API_KEY` and, if needed, `LLM_MODEL` before the last command.

## Technical details

- **Score:** record hygiene (50 checks, applied by stage), buyer evidence, conversation signals and technical risks, combined by weight.
- **Claims by the salesperson:** they earn 0.35 of a point where a buyer quote earns 1.
- **Bad records:** a broken record is left unscored and named on the page while the rest of the run goes on. A government deal in the sample is skipped.
- **Audit log:** entries are linked by hashes, so an edited entry shows. Someone who rewrites the whole chain, or drops the last entry, is not detected.
- **Privacy:** there is no sign-in. All visitors share one state in memory. With a model set, the buyer lines of each deal go to that gateway, also of a record that is too broken to score. Only the government deal is kept back.
- **Tests:** evidence rules, the quote check, model failure, refused writes, overrides, bad records, the audit chain and the backtest.
- **Not included:** a real CRM, call recording, a scheduler for the nightly run and saved data.
