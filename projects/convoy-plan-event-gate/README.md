# A gate between an AI's convoy plan and dispatch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://convoy-plan-event-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Trucks must take supplies to three outposts, and a wrong plan can strand them. This app checks
a drafted plan against the rules, asks a person to approve it, and only then sends it on to
dispatch.

**Live demo: [convoy-plan-event-gate.demo.tanglement.ai](https://convoy-plan-event-gate.demo.tanglement.ai)**

The places, trucks and supplies are invented.

![A drafted plan that the gate has blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/convoy-plan-event-gate/docs/main.webp)

## Try it

1. The page opens on a recorded sample draft, marked **BLOCKED**: a heavy truck on a weak bridge, no escort on a risky road, and a truck in the workshop.
2. Press **2. Draft a corrected plan**. It passes and needs two approvals because it carries medical cargo.
3. Press **Approve**, then **Approve** again with the second name. Press **Publish again**: the repeat is dropped.
4. Press **Reset**, **2. Draft a corrected plan**, **4. Close the river bridge**, then **Approve**. The plan is checked again and refused.
5. Press **Run the eval** to see the labelled cases, or **Ask the live model** to put a model's draft through the same gate.

## What it does

| Part | What it does |
|---|---|
| Gate verdict | Passed or blocked, with reasons |
| Proposed plan | Destination, route, trucks, load, departure hour and escort |
| Event stream | Shows approved, rejected and out-of-date notices |
| Positions, routes, trucks and depot | The picture the plan is checked against |
| Labelled cases | Runs the eval and times the gate |

## How the AI is kept honest

- **Code decides what passes.** A draft must fit a fixed shape, then meet rules on trucks, loads, bridges, routes, timing, escort and stock. The rules cover only the top priority outpost's full needs, so a plan can leave others out.
- **A passed plan is checked again before publishing.** If it uses a route closed since the draft, it is refused. A plan already published is not rechecked.
- **Risky plans need two names.** A high-risk road or medical cargo asks for two different typed names. There is no login, so one person can type both.
- **A quick repeat publish is dropped.** Each plan has a message id. With NATS, the stream remembers it for ten minutes. A later repeat can go out again.
- **A rejected model draft gets one retry.** The first reasons go back to the model. If no gateway is set, a rules planner drafts instead. A used-up model allowance shows an error instead.

![A plan refused after the river bridge closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/convoy-plan-event-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Sample draft or rules planner]
  A -->|optional| M[Model gateway]
  P --> G[Gate in code]
  M --> G
  G --> R[Human approval]
  R --> G
  G --> S[(Event stream)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Stream | NATS JetStream when `NATS_URL` is set, otherwise a stand-in inside the app |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

With Docker, which starts a NATS server in the same container:

```bash
docker build -t convoy-gate . && docker run --rm -p 8080:8080 convoy-gate
```

Or with Python 3.11 or newer:

```bash
pip install -e ".[dev]"
python -m pytest -q
python -m convoygate.evaluate
uvicorn convoygate.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Files:** `gate.py` holds the checks, `planner.py` the two planners, `service.py` approval and publishing, `bus.py` the stream.
- **Notices:** approved, rejected and stale notices go on separate subjects. When the plan shown is blocked, a short rejection goes on the stream.
- **State:** held in memory. The stream is held in memory too.
- **Eval:** 15 of 15 bad proposals are caught and 2 of 2 good ones pass.
- **Privacy:** approver names are not sent to the model.
- **Not included:** login, a real escort vehicle, and a store that survives a restart.
