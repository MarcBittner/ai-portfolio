# Cloud service error budget release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-error-budget-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud platform team has to decide whether to keep releasing after a month of outages. This
app takes a service's reliability target and its incidents, works out how much downtime budget
is left, and says ship, slow or freeze. A model may propose the figures; code checks them.

**Live demo: [cloud-error-budget-release-desk.demo.tanglement.ai](https://cloud-error-budget-release-desk.demo.tanglement.ai)**

All services and incidents are invented, and setting a posture changes nothing outside the app.

![Verified freeze proposal for the Document API](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-error-budget-release-desk/docs/main.webp)

## Try it

1. **Document API, 99.9% month** is already selected. Press **Run it**. The 30 minute upgrade is left out, 45 unplanned minutes exceed the budget, and the result is freeze.
2. Press **Set the release posture (simulated)**. The decision appears in the Audit table.
3. Choose **Search index, quiet month**, then **Run it**. One short incident leaves 97% of the budget, so the result is ship.
4. Choose **Only maintenance** and press **Run it**. There is no unplanned downtime, so no change is proposed.
5. Under Bad proposals, press **Ships although the budget is spent**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Four sample months, each with its target and incidents |
| Run it | Shows the computed figures, checks and next steps, or that no change is proposed |
| Ask the model first | Asks a model for the figures and shows them if they verify |
| Bad proposals | Five hand-made wrong answers to run through the check |
| Audit | Lists the last 50 approve and reject decisions |
| Eval | Runs the cases and bad proposals offline and reports pass or fail |

## How the AI is kept honest

- **Code recomputes the figures.** A proposal is rejected unless its budget seconds, consumed seconds, remaining percent and action equal what code computes. Other fields in the reply are not checked.
- **Planned maintenance is left out.** Only incidents marked unplanned count toward consumed time. The app trusts that mark in the case data.
- **The model does not write the plan.** It is asked for four values. The steps come from a fixed list chosen by the action.
- **No unplanned downtime means no model call.** The app answers "no change" first. The one such case is Only maintenance; a month with a short outage still goes to the model.
- **A bad reply falls back.** A missing server, a reply without a JSON object or a wrong figure leaves the computed answer on screen with the reason. Some malformed replies, such as a null content field, can fail the request.

![A wrong proposal rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-error-budget-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> E[engine.py]
  E --> D[domain.py: cases, maths, policy, plan]
  E -->|optional| L[llm.py]
  L --> G[Chat completions server]
  A --> V[evaluate.py]
  V --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Cases in `domain.py`; runs and decisions held in memory |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the offline eval |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/cloud-error-budget-release-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first to use **Ask the model first** with a model.

## Technical details

- **Budget:** days times 86,400 times the allowed failure share, rounded down to whole seconds.
- **Posture:** freeze when consumed reaches the budget. Otherwise the remaining percent is rounded down, and 50 or less means slow.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. A reply marked `offline` counts as no answer. It sends the case text and an `x-visitor-id` header: the first `x-forwarded-for` value, unchecked, or else the client address.
- **Shared state:** the audit list is held in memory and seen by all visitors. `/api/audit` returns the last 50 entries. A restart clears it.
- **Run ids:** about 200 runs are kept. After that, new runs reuse the same id, so approve soon after running.
- **Decisions:** deciding a run twice returns 409 while the run is still kept.
- **Eval:** the cases were written for this app, so it tests the rules, not accuracy on real data.
- **Not included:** real monitoring data, a deploy system, sign-in.
