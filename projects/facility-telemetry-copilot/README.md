# Data-centre alarm copilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://facility-telemetry-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a cooling or power unit raises an alarm, a site team has to find out why before touching it.
This app reads the live readings, the event log and the equipment manuals together, names a
likely cause with its evidence, and holds any change to the plant until someone approves it.

**Live demo: [facility-telemetry-copilot.demo.tanglement.ai](https://facility-telemetry-copilot.demo.tanglement.ai)**

The equipment, manuals and readings are invented.

![A cooling unit alarm traced to a changed pump setpoint](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/facility-telemetry-copilot/docs/main.webp)

## Try it

1. Press **1. Investigate the CDU alarm**. **What the agent did** lists its steps, and the conclusion is a pump speed setpoint changed during commissioning. Click an evidence chip to see the readings, event or manual text behind it.
2. On a first visit, press **2. Propose the fix (waits for approval)**, then **Try to run without approval**. It is refused and logged. Press **Approve** and it runs in the simulator.
3. Press **3. Generator alarm: expected?** The alarm falls inside a planned load-bank test, so the answer is no action.
4. Press **4. Rack sensor spike**. A brief jump with flat neighbouring readings is a sensor fault, also no action.
5. Press **5. Show the eval**. Per-cause scores and the gate appear, and chiller fouling scores 5 of 8.

## Screens

| Screen | What it does |
|---|---|
| Incident | Six invented alarms with readings, agent steps, tested causes, actions and an audit log |
| Ask the manual | Searches the manual sections and shows the best matches |
| Eval | Per-cause scores, gate values and the incidents it misses |

## How the AI is kept honest

- **Code picks the cause, and a model only words it.** Fixed checks test six causes, and the actions come from the manual section found for the winner. A model summary is dropped unless its text contains an involved unit's name. The limit: a reply with the wrong cause or the opposite advice can pass.
- **The conclusion points at its evidence.** Evidence chips open the reading slice, log event or manual section, and the eval checks that each cited id resolves. The limit: an id that resolves does not prove the cause.
- **A change to the plant waits for approval.** While a proposed action is held, running it before approval is refused and written to the audit log. The limit: there is no sign-in, and "operator" is a label.
- **Some alarms get no action.** The guided generator test and sensor spike end that way, and three fouling test cases end in escalate. The limit: it knows only these written patterns, and some signal shapes make the request fail.
- **The audit log is a hash chain.** Changing the action or event of a kept entry without recomputing the hashes breaks the check. The limit: the hash has no key, and dropping the newest entry is not noticed.

![The evaluation gate with the fouling cases it could not decide](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/facility-telemetry-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[api.py: FastAPI]
  A --> G[generate.py: invented incidents]
  A --> Y[agent.py: cause checks]
  Y --> D[detect.py: shape of a signal]
  Y --> R[retrieve.py: manual search]
  A --> C[actions.py: approval and audit]
  A --> L[llm.py]
  L -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script and SVG charts |
| Manual search | BM25, written in the project |
| State | Python memory |
| Tests | pytest, plus an offline eval |
| Container | A Dockerfile that runs the server |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://127.0.0.1:8031.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Data:** 120 one-minute readings per tag, rebuilt from the incident name and a seed. The page shows seed 0.
- **Detection:** the first 40 readings give a baseline.
- **Eval:** six causes on 8 seeds each, so 48 incidents, plus 12 manual questions. Three fouling cases come out inconclusive. The incidents were written alongside the rules, so it is a regression check, not a benchmark.
- **Model:** set `LLM_GATEWAY_URL` to offer model wording through the checkbox at the top of the page. The app sends no key or model name. A visitor value goes along in a header. A refused connection or HTTP error leaves the built-in text; a reply in an unexpected shape can make the request fail.
- **Manual answers:** a model answer is kept only if each citation in the recognised form is one of the top two sections.
- **State:** actions and audit logs are kept in memory by session id, which the page holds per browser tab. Past 300 sessions the least recently used one is dropped, and a restart clears them.
- **Not included:** real building protocols, stored history, or control of real equipment.
