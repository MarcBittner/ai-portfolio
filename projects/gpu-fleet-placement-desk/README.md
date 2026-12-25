# GPU fleet placement desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-fleet-placement-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that run AI models pay for graphics cards (GPUs) by the hour, and a few badly set up
machines can cost speed without anyone noticing. This app places model services on a mixed
fleet, shows what happens when a cloud takes its cheap machines back, and lists faulty
machines with a fix that waits for approval.

**Live demo: [gpu-fleet-placement-desk.demo.tanglement.ai](https://gpu-fleet-placement-desk.demo.tanglement.ai)**

The fleet, the services, the prices and the faults are invented. No real machine is touched.

![Placement tab comparing cost-aware placement with a spread baseline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-fleet-placement-desk/docs/main.webp)

## Try it

1. **Placement** opens first. Compare **Cost-aware placement** with **Baseline (spread)**: the same services cost 31.6% less per used GPU-hour. Press **Manifest** on a service to read its Kubernetes Deployment.
2. Open **Spot reclaim** and press **Reclaim eu-west spot capacity**. The page shows 4 nodes reclaimed, 32 pods displaced, and 4 replicas of the reranker that cannot be placed.
3. Open **Node audit**. On a fresh fleet (the demo is shared, and **Reset fleet** on **Audit log** restores it), go to the fleet-wide driver bump and press **Approve**. It is refused because it touches all 136 GPUs. Press **Approve canary batch**, which approves 8 nodes, 23.5% of the GPUs.
4. Press **Run simulated apply** on the same card, wait two seconds for the cards to redraw, then open **Audit log** to see the approval and the apply. **Reset fleet** starts over.

## Screens

| Screen | What it does |
|---|---|
| Placement | Where each service runs, the spend per hour and per used GPU-hour, the comparison, and a manifest per service |
| Fleet | Each node with its price, driver, kernel, memory settings, disk use and GPUs in use |
| Spot reclaim | Takes back the spot nodes of one region on a copy of the fleet and places the pods again |
| Node audit | Node faults and the planned driver rollout, with the share of GPUs each touches |
| Audit log | Approvals and applies in order, and the reset button |

## Why it is built this way

- **A fixed rule places the services, so the numbers can be worked out again.** Services go in priority order, and each replica takes the cheapest free GPU that fits its memory, region and spot rule. The limit: it places one replica at a time and does not search for the cheapest plan overall.
- **A service marked as not spot-tolerant is never placed on a spot node.** The scheduler drops spot nodes for it, and its manifest excludes them and carries no spot toleration. The limit: the mark is set by hand in `fleet.py`.
- **One approval covers at most 25% of the fleet's GPUs.** The server makes this check, so a direct API call is refused too. The limit is per approval, not over time: five canary batches, one after another, roll the driver bump across the whole fleet.
- **The server refuses to apply a change that has not been approved.** The limit: there is no sign-in, so anyone who can reach the app can approve.

![Node audit tab with the fleet-wide driver bump refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-fleet-placement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scheduler]
  A --> M[Manifest builder]
  A --> D[Desk state in memory]
  D --> C[Audit checks]
  S --> F[Invented fleet and services]
  D --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Output | Deployment YAML through PyYAML; Ansible plays and kubectl commands as text |
| Page | One static HTML file with its own script |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root, then open http://localhost:8080.

```bash
cd projects/gpu-fleet-placement-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gpufleet.api:app --port 8080
```

## Technical details

- **Privacy:** there are no accounts and no database. Approvals and the log live in the server's memory, and all visitors share them.
- **Data:** 22 nodes with 136 GPUs and eight services, written in `fleet.py`. Some text on the audit cards, such as the bandwidth figure, is fixed and not computed from that data. No command is run on a machine.
- **Placement limits:** the scheduler does not read the audit findings, so a node with driver drift or a full disk still receives pods. The baseline puts each replica on the node with the largest free share. It is a stand-in, not the Kubernetes scheduler.
- **Apply limits:** an apply changes a field on the node in memory. No Ansible play or kubectl command is executed. The commands shown for the driver bump drain only its first three nodes.
- **Tests:** they cover the memory and region rules, the saving against the baseline, the eu-west reclaim, the planted faults, the approval limit, apply without approval, and the manifest.
- **Not included:** a cluster connection, live metrics and real prices.
