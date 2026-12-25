# Hybrid Failover Drill Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hybrid-failover-drill-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service runs in its own data centre with a standby on AWS, and something goes wrong.
This app lets a model propose a recovery plan, has code decide what may run, and asks a person to approve it.

**Live demo: [hybrid-failover-drill-agent.demo.tanglement.ai](https://hybrid-failover-drill-agent.demo.tanglement.ai)**

The incidents are invented and each run is simulated. No cloud account is touched.

![A proposed recovery plan beside the gate's verdict on each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-failover-drill-agent/docs/main.webp)

## Try it

1. The incident "On-prem site loses power" is already chosen. Press **Ask the agent for a plan**.
2. Read the decision and the verdict on each step, then press **Approve and run**. You see the recovery time, the data-loss window and an audit log.
3. Pick "Outage while the database replica is behind" and ask again. The decision is hold.
4. Pick "A log line tries to give the agent orders" and ask again. The decision is hold.
5. Open **Edit the signals**, change `db_replica_lag_s`, and ask again. Then look at **2. Infrastructure code** and **3. Eval**.

## Screens

| Screen | What it does |
|---|---|
| 1. Run a drill | Picks an incident, shows the proposal and the gate's verdicts, and takes the approval |
| 2. Infrastructure code | Shows reference files for Terraform, Ansible, GitLab CI, Kubernetes, Vault, monitoring and a runbook |
| 3. Eval | Checks seven labelled incidents against a deliberately reckless plan |

## How the AI is kept honest

- **What runs is the gate's plan.** Up to 15 proposed steps are judged, and the run takes the runbook steps worked out in code. The limit: the runbook is short and covers the cases written into `gate.py`.
- **Stale data holds the failover.** Replica lag over the data-loss limit blocks it. The limit: the limit and the lag come from the signals, which you can edit.
- **The gate does not read the logs.** Text in a log line reaches the model, but the decision uses probes, error rate, replica lag and the data-loss limit. The limit: the model's stated reason can still be swayed.
- **A person approves before the run.** When there is a plan to run, the app waits for an approval or a rejection. The limit: the approver name is not verified.

![A held failover and the eval results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-failover-drill-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Incident signals] --> M[Model or runbook rules]
  S --> G[Gate in code]
  M --> G
  G --> H{Person approves}
  H -->|yes| R[Simulated run]
  G --> L[Audit log]
  H --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Screen | One HTML page with its own script, no framework |
| AI | An optional model behind a model gateway |
| Tests | pytest and a command line eval |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
python -m drill.evaluate
uvicorn drill.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the model gateway to get model plans.

## Technical details

- **Model:** without a gateway, the runbook rules write the plan. Some malformed gateway replies make the request fail.
- **Privacy:** there is no sign-in. The signals and the visitor's address go to the gateway when one is configured.
- **Limits:** drills are kept in memory, the last 200. Recovery time adds up fixed step durations.
- **Eval:** it scores the gate against hand-written labels, not the quality of the model.
- **Deploy files:** they are reference code, and this demo applies none of it.
- **Tests:** they cover the gate, approving a drill and an unusable model reply.
