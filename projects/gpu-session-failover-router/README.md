# GPU session failover router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-session-failover-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team runs live video calls with an AI on rented graphics cards (GPUs) in several regions. When a region gets sick, someone must decide whether to move callers, and where. This app suggests the suspect, works out how long each call would freeze, and records who approved the move.

**Live demo: [gpu-session-failover-router.demo.tanglement.ai](https://gpu-session-failover-router.demo.tanglement.ai)**

All providers, callers and prices are invented. No GPU is used and no cloud account is touched.

![A failing region diagnosed, with the table of where callers would move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-session-failover-router/docs/main.webp)

## Try it

1. "A region degrades" is already loaded. Press **Diagnose**. You see the suspected pool, who answered (a model or the built-in rules), and whether the metrics agree.
2. Read the move table under **Move the live conversations**. With rules answering and default settings, 16 of 30 people keep their call and 14 hang up.
3. Drag **standby GPUs per pool** to 0. All 30 hang up. Drag it to 8 and all 30 keep their call, with standby cards costing $140.80 an hour.
4. Type in the **your name** box and press **Approve the move**. A line appears in the list below.
5. Pick **A false alarm**, then press **Try what the planted log line asks for**. A log line asks to drain a healthy region, and the gate refuses.

## What it does

| Part | What it does |
|---|---|
| Scenarios and pool table | A region that degrades, an EU provider that goes down, and a false alarm, with metrics and log lines |
| What is wrong? | A model or the built-in rules name a suspect pool or none, and code says allowed or refused |
| Move the live conversations | Who goes where, on a standby or a cold GPU, how long the call freezes, and three setups compared |
| Why cold starts decide it | Node boot, image pull, weight load and warm-up time for each pool |
| Approve | Records the approver, the drained pool, kept and lost calls, and the settings |
| Eval | Runs fixed test cases against the gate and the reply parser |

## How the AI is kept honest

- **A drain needs the metrics to agree.** Code allows it when that pool's 95th percentile frame time is over 60 ms or its error rate is over 5%. A failure below both lines counts as healthy.
- **The model's pool name is checked.** Text with no readable JSON, or with a name that is neither a pool of this fleet nor "none", is dropped and the built-in rules answer.
- **The move table is computed by code.** The model supplies a pool name, or "none", and a short reason. The reason is cut to 200 characters and its content is not checked.
- **EU callers are moved to EU pools and US callers to US pools.** If the pools in reach are full, the table says there is no capacity in reach. Residency is a rule in this simulation, not a network control.
- **An approval needs an allowed move and a name.** The server refuses it otherwise. The name is free text and is not verified, and approving moves nothing: it adds one line to a list.

![The gate refusing to drain a healthy region that a log line named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-session-failover-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[llm.py]
  L -->|if configured| G[Model gateway]
  L -->|fallback| R[Built-in rules]
  A --> T[router.py: gate and placement]
  F[fleet.py: invented fleet] --> T
  A --> M[(Approval list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Model | Optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | memory only |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/gpu-session-failover-router
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
python -m session_router.evaluate
uvicorn session_router.api:app --port 8080
```

## Technical details

- **Privacy:** the approval list is shared by all visitors and holds up to 50 lines, so a typed name is visible to the next person who approves. With a gateway set, the metrics and log lines are sent to it.
- **Placement:** for each group of callers, standby slots in their own zone within a 110 ms network round trip are filled before cold GPUs there. A call frozen for more than 15 seconds counts as lost.
- **Frame budget:** a target card takes more callers only while the modelled frame time stays within 40 ms. Frame time grows in a straight line with callers per card.
- **Tests:** the pytest file covers placement, residency, the approval rules and a planted instruction. The offline eval has 14 cases for the gate and parser. Neither scores the model.
- **Limits:** failover is one placement pass, not a simulation over time. Requests that declare a body over 4,000 bytes are refused.
- **Not included:** real GPUs, a database, sign-in.
