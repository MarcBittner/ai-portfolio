# Moving people and scope so three teams still make the date

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-team-delivery-rebalancer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

Three engineering teams owe a quarter of work, and one of them is waiting on another. This app
shows what will miss the date, proposes moving people or cutting work, and checks the sums.

**Live demo: [multi-team-delivery-rebalancer.demo.tanglement.ai](https://multi-team-delivery-rebalancer.demo.tanglement.ai)**

The teams and numbers are invented.

![Findings and a proposed change with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-team-delivery-rebalancer/docs/main.webp)

## Try it

1. Press **Overloaded API team, late dependency**. The findings show two teams over capacity, a late handover and a short testing window.
2. Press **Ask the model**. A change appears with a pass or fail line for each check, and the name of what proposed it. A small model can take a while and can be blocked.
3. Press **Use the rule planner**, then **Approve**. The quarter plan appears with an audit line.
4. Press **Try a risky change by hand**. It is marked BLOCKED and the reasons are listed.
5. Press **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Three prepared cases, with numbers you can edit |
| What the checks find | Load per team and what would miss the date |
| Ask the model | A model proposes one change |
| Use the rule planner | A change worked out by fixed rules |
| Approved output | The quarter plan and the latest audit lines |
| Run evaluation | Scores the findings, the change checks and the rule planner on set cases |

## How the AI is kept honest

- **Code does the sums.** Loads, the late handover and the testing window are computed from the numbers. The limit: the handover rule, two engineer-weeks cut from Platform API for one week earlier, is an assumption.
- **A proposed change is checked.** A lender keeps capacity about 10% or more above its committed work, a cut is at most 30% of a loaded team's work, testing starts at most two weeks early, and the result must have no blocking finding. The limit: a team loaded to exactly 100% passes.
- **A failed model change gets a second try.** There are two tries in all, and a second readable change that fails is shown as blocked. The limit: if the second try gets no readable reply, the rule planner answers instead.
- **The rules answer when the model cannot.** No gateway, no reply or two unreadable replies lead to the rule planner, and the page says so. The limit: some oddly shaped replies fail the request.

![A risky change blocked, with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-team-delivery-rebalancer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app] --> F[Findings]
  A --> P[Rule planner] --> C[Change checks] --> A
  A -->|optional| G[Model gateway] --> C
  A -->|passed only| Q[Quarter plan]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Three cases in code; proposals and audit lines held in memory |
| AI | An optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/multi-team-delivery-rebalancer
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rebalance.evaluate
uvicorn rebalance.api:app --port 8000
```

Then open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before starting. The app sends it no key and no model name.

## Technical details

- **Approval:** a change that failed a check is refused. There is no login and no approver name, and the audit line records only an ID, the source and the change.
- **Privacy:** with a gateway set, **Ask the model** sends it the team numbers, with a visitor ID that is usually the caller's network address.
- **The rule planner:** it is a simple step-by-step rule, and it can produce a change that fails the checks on numbers you type in.
- **Units:** engineer-weeks over a 13-week quarter. This is a planning model, not a scheduler.
- **Evaluation:** it covers the offline paths, not the live model.
- **Main routes:** `/`, `/health`, `/api/analyze`, `/api/propose`, `/api/check`, `/api/approve/{pid}`, `/api/eval`.
- **Not included:** no import from a planning tool, no database and no accounts.
