# Plan a network change without surprising anyone

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-change-and-maintenance-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Taking one switch out for an upgrade can overload the links that remain, and the customers
on them notice. This app says which links go dark, who is affected and whether the change can
run at that hour, and it helps the person on call find why a link is failing.

**Live demo: [network-change-and-maintenance-planner.demo.tanglement.ai](https://network-change-and-maintenance-planner.demo.tanglement.ai)**

The network, the tenants and the incidents are invented.

![A rejected change with the reason and the load on each link](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-change-and-maintenance-planner/docs/main.webp)

## Try it

1. A spine upgrade at 14:00 is loaded. Press **Assess**. It is rejected: the serving tenant's busiest leaf would run at 83% outside its quiet window.
2. Press **Use suggested window**. At 03:00 the same change is approved with conditions.
3. Choose the change that upgrades two spines at once. It is rejected, and a one-device-at-a-time plan appears below.
4. Choose CR-103 and press **Plan**. You see the files, four gates, commands for each device in the change, a playbook and a rollback.
5. Open **On-call triage**, press the first starred case and **Investigate**. Press an evidence chip to see the reading behind it, then **Propose action** and **Approve**.

## Screens

| Screen | What it does |
|---|---|
| Change request | Gives a verdict, reasons, conditions and the load on each leaf that stays up |
| Plan and rollback | Renders the commands, playbooks, a branch name and the gates |
| On-call triage | Reads logs, optics and counters and tests each cause |
| Approvals | Shows the record of proposed and decided actions |
| Eval | Runs the labelled cases offline |
| Fabric | Lists the devices, vendors and free ports |

## How the AI is kept honest

- **Code decides and the model explains.** Capacity, verdicts and causes come from fixed rules. A model brief has its digits checked against the facts. The check is narrow, and its wording is not checked.
- **One cause must stand alone.** If no tested cause or more than one is supported, the answer is unknown and the advice is to escalate.
- **The second opinion is picked from a list.** The model's reply must contain a listed cause, and the page marks whether it matches the tests. A reply naming several counts as the first on the list.
- **An action waits for a person.** A proposed action does nothing until it is approved, and a draft change the planner rejects is blocked. There is no sign-in, so any visitor can decide.
- **The rollback is built from the plan.** It undoes the drain and change steps. The check works on a model of those steps, not on the vendor commands.

![The plan with its gates, commands and rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-change-and-maintenance-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> C[Change assessment]
  C --> F[(Fabric model)]
  A --> P[Plan and rollback]
  A --> T[Triage tests]
  T --> Q[Approval queue]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| State | Approvals in memory |
| Tests | pytest, Ruff and an offline eval |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/network-change-and-maintenance-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m netchange.evaluate
uvicorn netchange.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Network:** 4 spines, 6 leaf and 2 border switches, one 400G link from each lower switch to each spine, four vendors and five tenants with quiet windows.
- **Load rule:** above 75% of uplink is tight and above 100% is congested, which rejects. A tight or lost service must fit the tenant's quiet window.
- **Eval:** 12 seeded incidents and 10 labelled change requests, run without a model.
- **Data:** the network and its traffic are fixed. The approval list is cleared on restart.
- **Limits:** no device is contacted. The commands and playbooks have not been run on hardware, and the playbook's final checks refer to values it never collects.
- **Not included:** sign-in, live telemetry and a real Git push.
