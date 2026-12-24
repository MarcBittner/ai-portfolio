# GPU Fleet Incident Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slurm-k8s-fleet-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When computers with expensive graphics chips fail, an engineer has to find the cause without taking
too many healthy machines away. This app ranks likely causes, puts the fix steps in order, refuses
a risky step, and writes an update for the customer.

**Live demo: [slurm-k8s-fleet-incident-desk.demo.tanglement.ai](https://slurm-k8s-fleet-incident-desk.demo.tanglement.ai)**

The machines, jobs and incidents are invented. Commands are written to a log and are not run.

![An incident with ranked causes and an ordered fix plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slurm-k8s-fleet-incident-desk/docs/main.webp)

## Try it

1. Press **Reset demo**, then open **INC-101**, the stalled training run. Under **Ranked root causes** a faulty network link leads at 100%, and a software bug follows at 30%.
2. In the fix plan, press **Apply** on the second step, the drain. It is refused, because the job must be requeued first.
3. Press **Apply** on the first step, then on the drain again. It is refused again: half of the group would be out of service, and the limit is 25%.
4. Press **Incidents**, open **INC-102** and apply both of its steps. Three machines return, and the customer update says the incident is resolved.
5. Go back to **INC-101** and apply the drain. It now works. **Change log** lists the steps with their commands.

## Screens

| Screen | What it does |
|---|---|
| Incidents | Five incidents with severity, likely cause and status. A click opens the evidence, causes, fix plan and customer update |
| Fleet | 18 machines in three groups, with state, kernel and the share out of service |
| Change log | The steps applied so far and the command each one stands for |

## Why it is built this way

- **A fix may not take too much of a group out of service.** Before a step that takes a machine away, the server counts the machines that would be out and refuses above 25%. Limit: it counts machines, not free capacity or running work.
- **Steps run in order.** A step that needs an earlier one is refused until that one is applied. Limit: the app records that a step was pressed, not that the repair worked.
- **Each score can be checked by hand.** It is the weight of the signals seen, divided by the total weight for that cause, and the page lists the signals seen and not seen. Limit: the weights are set by hand and the signals are typed into the sample incidents, not read from the command output.
- **A weak cause is not presented as fact to the customer.** Below 60% the update says the cause is still being confirmed. Limit: the five samples score 100%, so this was tried by removing signals in code. The line that no data was lost is fixed text, and the app does not check it.

![A refused drain with the machines that are already out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slurm-k8s-fleet-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Cause ranking]
  A --> D[Desk: step order and capacity limit]
  T --> D
  D --> F[(Simulated fleet in memory)]
  D --> L[Change log]
  D --> C[Customer update]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Cause rules | `triage.py`, a table of signals, weights and fix steps |
| Data | Sample fleet and incidents in memory, no database |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. The app opens on port 8080.

```bash
cd projects/slurm-k8s-fleet-incident-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn fleetdesk.api:app --port 8080
```

## Technical details

- **Sample fleet:** 120 GPUs. Two groups are run by Slurm for training and batch work, and one by Kubernetes for serving models.
- **Old checkpoints:** a requeue is refused when the last checkpoint is more than 30 minutes old. The sample job's is 20 minutes old.
- **No model:** causes, plans and updates come from fixed rules and text templates.
- **Status:** an incident is resolved when its listed steps are applied. No health check follows.
- **Privacy:** there is no sign-in. All visitors share one state in memory, and **Reset demo** or a restart restores it.
- **Tests:** the leading cause per incident, the refused and then allowed drain, step order, machine states, the customer wording and unknown ids.
- **Not included:** a connection to a real cluster, alert intake, sending the update and saved history.
