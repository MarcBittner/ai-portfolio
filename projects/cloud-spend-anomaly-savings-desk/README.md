# Cloud spend alerts and savings tracking

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-spend-anomaly-savings-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that watches a cloud bill has to notice a jump, find out who owns it and check that promised savings arrive. This app does that for four teams: budget alerts, spike detection, follow-up and savings tracking.

**Live demo: [cloud-spend-anomaly-savings-desk.demo.tanglement.ai](https://cloud-spend-anomaly-savings-desk.demo.tanglement.ai)**

The billing data, teams and people are invented.

![Budgets and alerts for four teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-spend-anomaly-savings-desk/docs/main.webp)

## Try it

1. Press **engineer**, then **Raise budget 10%** on inference-platform. It is refused. Press **finance** and try again. The budget updates.
2. Under **Anomaly follow-up**, on the inference-platform card, press the assign button, then **Explain**, then **Agent: propose action**. Without a model gateway the proposal is saving R1. Press **Approve** and R1 moves to accepted.
3. On the R1 row press its button twice, to mark it implemented and then verified. The captured total rises. The page records 85 percent of the estimate as the realized saving.
4. Press **Check the change** with 8 units selected: the verdict is block. Choose web-services, cpu-general-hour and 1 unit, and press it again: pass.
5. Press **Send with X-API-Key**. One row is accepted and two are rejected with reasons. **Send with a wrong key** gets a 401.

## What it does

| Part | What it does |
|---|---|
| **Budgets and alerts** | Month to date, forecast and alert state for four teams. |
| **Anomaly follow-up** | Lists spikes and takes them from open to resolved. |
| **Optimization tracking and savings capture** | Moves four recommendations from proposed to verified. |
| **Pull request cost check** | Prices added units against the team's forecast headroom. |
| **Ingest a billing file (API key)** | Takes billing rows. |
| **Activity** | A log of changes such as budgets, assignments and ingests, and **Reset demo data**. |

## How the AI is kept honest

- **Code does the money arithmetic.** Forecast, spike size and savings totals are computed in [engine.py](src/spend/engine.py). The limit: the forecast has no seasonality.
- **Dollar figures from the model are checked.** When the check finds an amount that does not match the data, a rule-based explanation is used. The limit: the check allows small differences, and percentages and claims in words pass.
- **A proposed tool call is checked.** The tool must be one of three, with the right arguments and this team's own owner or recommendation. The limit: the reason text that comes with it is not checked.
- **A proposed action waits for Approve.** Proposing changes no saving or follow-up. The limit: there is no password, so anyone can sign in as either role, and approving a tighter alert changes no alert limit.

![A follow-up with its proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-spend-anomaly-savings-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> T[Token and API key checks]
  A --> E[Money and workflow code]
  E --> D[Billing rows in memory]
  A --> X[Model steps and checks]
  X -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| State | In memory |
| Model | Optional, through a model gateway |
| Packaging | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-spend-anomaly-savings-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn spend.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

**Data.** 65 days of generated rows from a fixed seed.

**Alerts.** A team is near its limit at 90 percent of budget in the forecast and over above 100. A spike is a day, among the last three of the data period, above the 14-day baseline mean by three standard deviations, with at least $300 of excess in all. The standard deviation has a floor of 5 percent of the mean.

**Sign-in.** A signed token carries the role and expires after at most an hour. The demo API key for `POST /api/ingest` is in the page, so it protects nothing here.

**Privacy.** When `LLM_GATEWAY_URL` is set, explaining and proposing send the gateway the team, service, spend figures, spike date and main SKU, and a proposal adds the owner and recommendations. The change check sends the cost change, headroom and verdict. A visitor id header is passed on when one arrives. Without a gateway, rule-based answers are used and labelled when first shown.

**Limits.**

- State is shared by visitors and resets on restart.
- Explain, the change check and reset need no sign-in.
- A gateway reply with an unexpected shape can make a request fail.

**Tests.** pytest covers the two planted spikes, the over and on-track budget states, the workflow steps, sign-in checks, ingest and stand-in model replies.
