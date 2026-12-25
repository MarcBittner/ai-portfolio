# GPU cluster incident assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-cluster-incident-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A training job on many graphics processors slows down or hangs, and someone has to say where the
fault is and who must fix it. This app reads the logs, says who owns the fault, shows
the log lines, and drafts the message to the customer.

**Live demo: [gpu-cluster-incident-assistant.demo.tanglement.ai](https://gpu-cluster-incident-assistant.demo.tanglement.ai)**

The cluster, the job and the logs are invented. Changes are simulated.

![The verdict for a GPU that left the bus, with its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cluster-incident-assistant/docs/main.webp)

## Try it

1. Open the page. The first incident is analysed: the owner is the provider, with the node, the GPU and the kernel log lines.
2. Scroll to the proposed changes. The rolling reboot of a switch's eight nodes is marked blocked, at 50% of the cluster.
3. On the first change press **Approve**, then **Apply (simulated)**. Apply is disabled until you approve.
4. Press **Audit** to see those events, then **Eval** for scores on 70 generated cases.
5. Press **Incident**, then pick healthy: no fault found. Pick env: the owner is the customer.

## What it does

| Part of the page | What it does |
|---|---|
| Incident | Seven sample incidents, each with a verdict and its raw logs |
| Eval | Scores the analyser on generated incidents |
| Audit | Proposals, approvals and simulated applies in your session |

Under messages it shows a customer update, with a provider ticket, runbook and proposed Prometheus alert where the incident calls for them.

## How the AI is kept honest

A model is optional. It only rephrases the customer update. **Rewrite with the model** asks for it, and by default a configured server also asks for the samples at start.

- **Findings come from parsing rules.** Code reads the generated logs and tables and applies fixed rules to them. The limit: the rules know these generated formats, not real logs in general.
- **A model rewrite is checked before it is shown.** The check compares digit runs with the facts and looks for the measured bandwidth and shortfall. The limit: adding "not" to a blame sentence can still pass.
- **Changes above a quarter of the cluster are blocked.** Approval is refused when a change touches more than 25% of the nodes. The limit: the limit counts nodes, not running jobs.
- **Apply needs an approval first.** The server refuses it on a proposed change. The limit: any typed name approves, and an applied change can be approved and applied again through the API.
- **The eval runs on generated incidents.** Seven kinds of incident run with ten seeds each. The limit: the generator and the rules were written together, so a pass says little about accuracy.

![The eval table for the seven kinds of incident](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-cluster-incident-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Incident generator] --> A[Analyser rules]
  A --> P[Proposed changes]
  P --> K[Approval and audit log]
  A --> D[Message templates]
  D -.->|rewrite| M[Model gateway]
  M --> V[Figure and owner check]
  G --> E[Eval]
  A --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One HTML file with inline script |
| State | In memory, per session id |
| Model | Optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gpu-cluster-incident-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gpu_incident.evaluate
uvicorn gpu_incident.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Data:** a 16-node, 128-GPU cluster running one job on four nodes. Each incident injects one fault, or none.
- **Faults:** a GPU off the bus, uncorrectable memory errors, a flapping link, heat throttling, poor placement and a job that forces TCP sockets.
- **Placement:** it is reported when the job spans both switches, no other fault is found and bandwidth is under 85% of 360 GB/s, after rounding.
- **Gateway:** set `LLM_GATEWAY_URL`. Some busy replies are retried. With the variable set and `PREWARM` left at 1, the app also asks for the seven sample rewrites at start.
- **Privacy:** the model receives the computed facts, and the gateway also gets your network address or session id.
- **Sessions:** old ones are dropped. The audit log is a plain list and a restart clears it.
- **Not included:** any connection to a real cluster, scheduler or ticket system.
