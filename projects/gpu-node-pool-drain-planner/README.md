# GPU node pool drain planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-node-pool-drain-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that run AI models must take graphics card (GPU) servers out of service to patch them,
and taking too many at once can stop a model. This app shows what one big shutdown would
break and splits the servers into smaller waves that keep each service running.

**Live demo: [gpu-node-pool-drain-planner.demo.tanglement.ai](https://gpu-node-pool-drain-planner.demo.tanglement.ai)**

The fleet, the services, the prices and the faults are invented. No real machine is touched.

![Rolling drain tab with planned waves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-node-pool-drain-planner/docs/main.webp)

## Try it

The numbers below are for a fresh fleet. The demo is shared, and **Reset fleet** on **Audit log** restores it.

1. **Rolling drain** opens first, on **Nodes with open findings**: 5 nodes that are safe to drain together, shown as two waves.
2. Press **H100 pool**. Draining all three at once is unsafe: chat-70b would go from 3 replicas to 0, and it needs 3. Two waves follow. Open **Commands** on a wave.
3. Press **All on-prem racks**. One big drain would leave coder-32b with nothing. The plan has four waves.
4. Open **Node audit** and press **Approve** on the fleet-wide driver bump. It is refused, since it touches all the GPUs. Press **Approve canary batch**, then **Run simulated apply**.

## Screens

| Screen | What it does |
|---|---|
| Rolling drain | Three maintenance scopes, the result of one big drain, the waves with their commands, and each disruption budget |
| Placement | Where each service runs, compared with a spread baseline, and a Deployment manifest per service |
| Fleet | Each node with price, driver, kernel, memory settings, disk use and GPUs in use |
| Spot reclaim | Takes back the spot nodes of one region on a copy of the fleet |
| Node audit | Faults on nodes, with a proposed Ansible play, commands, approval and simulated apply |
| Audit log | Approvals and applies, and the reset button |

## Why it is built this way

- **Each planned wave is checked against every service's budget.** The planner drains the wave on a copy of the fleet, places the services again and counts the replicas that fit. A wave holds at most three nodes. The limit: a moved pod counts as running at once, restart time is not modelled, and each wave is checked as if earlier waves were already back.
- **The page shows first what one big drain would break.** The same check runs on the whole scope and names the services that fall short. The limit: the overnight batch service has a minimum of 0, so losing it is not reported.
- **One approval of a node fix covers at most 25% of the fleet's GPUs.** The server refuses a larger one. The limit is per approval: several canary batches in a row can roll the whole fleet, and there is no sign-in.
- **The server refuses to apply a fix that has not been approved.** The limit: this gate covers the Node audit fixes. The wave commands are plain text that needs no approval.

![Node audit tab](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-node-pool-drain-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Wave planner]
  W --> S[Scheduler]
  A --> S
  A --> D[Desk state in memory]
  D --> C[Audit checks]
  D --> S
  A --> M[Manifest builder]
  A --> F[Invented fleet and services]
  D --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Output | Deployment YAML through PyYAML; PodDisruptionBudget YAML, Ansible plays and kubectl commands as text |
| Page | One static HTML file with its own script |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root, then open http://localhost:8080.

```bash
cd projects/gpu-node-pool-drain-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drainplan.api:app --port 8080
```

## Technical details

- **Budgets:** `drain.py` sets the minimum to 75% of a service's replicas, rounded up, and to 0 for the batch service. So chat-70b and coder-32b may lose none.
- **Scopes:** the findings scope holds the nodes of audit faults whose fix needs a drain. The planned driver rollout is not counted. The node with a full image store is left out, because its fix does not.
- **Commands:** each wave lists cordon and drain for its nodes. It does not list uncordon. Nothing is sent to a cluster.
- **Privacy:** there are no accounts and no database. Approvals and the log live in the server's memory, and all visitors share them.
- **Data:** 22 nodes with 136 GPUs and eight services, written in `fleet.py`.
- **Tests:** they cover placement, the refusals and the wave planner. When this was written, one of them failed: it looks for the page title of another app.
- **Not included:** a cluster connection, live metrics and real prices.
