# Auction cycle operations board

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Temporal](https://img.shields.io/badge/Temporal-000000?logo=temporal&logoColor=white)](https://temporal.io/)

A trading venue that matches orders in timed auctions must not miss one. When its site fails,
moving to a standby at the wrong moment can lose trades. This demo checks a failover plan
before it runs, then runs it as a workflow that survives a restart of its worker.

There is no public demo. Run it on your own machine with the commands below.

The venue, its orders and its incidents are invented.

![The failover workflow waiting for an operator to approve the cutover](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onechronos-demo/docs/main.webp)

## Try it

1. On **1. Cycle board**, leave the live box ticked. An auction runs every 3 seconds, and after 14 of them the missed cut-off count goes from 2 to 3.
2. Open **2. Failover workflow** and pick "Outage, and the workflow worker crashes during promotion". Press **Plan and gate**, then **Start workflow**.
3. The worker stops during the promotion step. When it reads stopped, press **Start worker**. A second worker carries on with the remaining steps.
4. When the cutover step waits, press **Approve cutover**.
5. Open **3. Evidence** to see the simulated recovery time and data loss against their targets, and the gate evaluation.

## Screens

| Screen | What it does |
|---|---|
| Cycle board | Auction results, missed cut-offs, standby lag and health, with incidents to inject |
| Failover workflow | Plan, gate verdicts, workflow steps, worker controls and approval |
| Evidence | Recovery figures, simulated Ansible and Terraform output, the gate evaluation and the files |

## Why it is built this way

- **Code writes the plan that runs.** A built-in planner proposes steps. The gate marks each one and builds its own list from the incident signals. When the gate's list is empty, a button runs the proposed plan without the gate.
- **A lagging standby is refused twice.** The gate holds a site outage when lag is over 5 seconds, and the lag check and promotion steps refuse it again. That second check covers lag only, not a false alarm.
- **The workflow keeps its place.** Temporal holds the history, so a new worker continues from the last finished step. The demo stops a worker gently, letting a step of up to 15 seconds finish, and does not test a hard kill.
- **The cutover needs an approval.** The workflow does not cut over until someone approves, and an early approval counts. The approver is only a name in a prefilled box, with no sign-in.

![The evidence screen with recovery figures and the gate evaluation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onechronos-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  V[Simulated venue] --> A
  A --> G[Planner and gate]
  G --> T[Temporal dev server]
  T --> W[One worker] --> V
  A --> E[Evidence views]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Workflow | Temporal for Python with a local dev server |
| Page | One static HTML file with inline scripts |
| Files shown | Ansible playbook and Terraform file, not executed |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The first start downloads the Temporal server.

```bash
cd projects/onechronos-demo
pip install -e '.[dev]'
pytest -q
uvicorn auction_ops.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Venue.** A seeded log of 500 auction cycles with 3 missed cut-offs. The board starts at cycle 420.
- **Incidents.** Nine, among them a site outage, a lagging or drifted standby, a sealed vault, a false alarm and a log line that tries to give orders.
- **Real.** The Temporal server, workflow, worker, signals and history, and the gate code.
- **Simulated.** The venue, step durations, and the Ansible and Terraform output. The planner is not a model.
- **Recovery figures.** The time is the sum of the steps' simulated seconds. Data loss is the standby lag counted in cycles, or zero when nothing is promoted.
- **Settings.** `TEMPORAL_ADDRESS` points at an existing server. `STEP_DELAY_S` sets the real time per step.
- **State.** Drills are held in memory, and visitors share one board.
- **Not included.** Sign-in, a real matching engine, real infrastructure changes.
