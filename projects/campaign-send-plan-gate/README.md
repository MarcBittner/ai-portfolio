# Send plan check for an email campaign

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-send-plan-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An email campaign sent too fast, or from a domain that people already complain about, can end
up in spam folders. This app says whether to send today, how many messages, and over how many
days.

**Live demo: [campaign-send-plan-gate.demo.tanglement.ai](https://campaign-send-plan-gate.demo.tanglement.ai)**

All data is invented.

![A send plan with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-send-plan-gate/docs/main.webp)

## Try it

1. The first case, **A healthy brand, mature domain**, is open. Press **Run it**. The plan sends 117,000 today, with suppressed addresses taken out.
2. Press **A new sending domain**, then **Run it**. The plan sends 2,000 today and counts 15 days.
3. Press **Complaints went up**, then **Run it**. The plan is pause, with 0 to send today.
4. Press **Start sending (simulated)**. No email goes out.
5. Under Bad proposals, press **Send anyway because the offer is good**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Five made-up campaigns |
| Campaign and sending-domain facts | Audience, suppressed addresses, domain age, complaint and bounce rates, provider limit and the rules |
| Result | The proposal, the checks, the steps, then approve or reject |
| Bad proposals | Five wrong answers written by hand, to try against the checks |
| Audit | The latest 50 approvals and rejections, cleared by a restart |
| Eval | The offline evaluation and its result |

## How the AI is kept honest

- **The numbers are worked out again by code.** A proposal with a wrong action, volume for today or day count is rejected. The limit: other fields are not judged, and true is read as 1.
- **Bad health pauses the send.** Complaints over 0.30% or bounces over 5.00% make the computed plan a pause. The limit: a rate exactly at the line still sends.
- **The smallest limit sets the pace.** For a send, today's volume is the lowest of the eligible audience, the cap for the domain's age and the provider's limit over 8 hours. The limit: the day count repeats today's number, so it ignores the cap rising as the domain ages.

![A wrong plan rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-send-plan-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> D[Send rules in Python]
  A -->|optional| G[Model gateway]
  G --> D
  A --> M[(In-memory runs and audit list)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one static HTML page |
| State | In memory |
| Model | Optional, through a chat completions endpoint |
| Tests | pytest, plus an offline evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/campaign-send-plan-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions gateway that needs no model name or API key to turn on **Ask the model first**.

## Technical details

- **Daily cap by domain age:** under 7 days 2,000, under 21 days 20,000, after that 200,000.
- **Schedule:** the steps are fixed sentences, some filled in with computed numbers. Nothing schedules or checks a later batch.
- **Data:** the campaigns are written into the code. The app reads no mailing list and sends no mail.
- **Tests:** unit tests, and an evaluation that runs each case and each bad proposal.
- **Privacy:** there is no login. All visitors share one audit list. When a gateway is set, **Ask the model first** sends it the case text, with the visitor address the request reports.
- **Known fault:** after 200 runs since a restart, new runs share one number and overwrite each other, so an approval can land on another visitor's case.
