# Detections in Git

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detections-in-git.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team needs to know that its detection rules still catch attacks after someone edits them to cut noise. This app starts from rules kept as files with tests, replays one day of logs that contains an attack, and checks a change before it can be merged.

**Live demo: [detections-in-git.demo.tanglement.ai](https://detections-in-git.demo.tanglement.ai)**

The users, hosts and log records are invented.

![The coverage map and the checks on a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detections-in-git/docs/main.webp)

## Try it

1. Open the page. The top line shows "5 of 7" techniques proven and 5 false alerts.
2. Press **Gap: draft a rule** on a red square. The page shows who wrote the rule and its checks. When they pass, press **Approve as reviewer and merge**.
3. Press **Only alert on PowerShell on servers**. It is **BLOCKED**, because the replayed attack ran on a workstation.
4. Press **Stop alerting on the software-deploy tool**, then **Approve as reviewer and merge**. False alerts drop to 0.
5. Press **Playbook** on an alert, then **Approve and run** on a step. The log records it as simulated.

## What it does

| Part | What it does |
|---|---|
| Pipeline | Turns four raw log shapes into one, enriches them, and lists the broken record with its reason |
| ATT&CK coverage | Marks seven techniques as proven, missed or without a rule |
| Pull requests | Runs the checks on three prepared changes |
| Alerts and response playbooks | Lists alerts with an answer key and runs simulated steps |
| The rules, as stored in Git | Shows each rule, its SQL and its test results |

## How the AI is kept honest

- **A model drafts, code decides.** A draft must use fields and operators the code allows, pass unit tests the model did not write and catch its technique on the replay without new false alerts. The limit: passing means passing those few tests and this one day.
- **Coverage is proven by replay.** A square turns green when a rule alerts on an event the answer key marks with the same technique as the rule. The limit: a variant of the attack could get past the same rule.
- **A change is blocked if it loses a replayed attack.** A noise change must also reduce false alerts. The limit: the deploy-tool exception would also hide an attacker who ran that command through the same tool.
- **A merge asks for approval.** So does a playbook step marked as changing the client's environment. The limit: there is no sign-in, and approval is a flag the page sends.

![The alert list with a playbook open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detections-in-git/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> P[pipeline.py: normalise and enrich]
  A --> E[engine.py: SQL, tests, replay, checks]
  A --> D[draft.py] --> G[gateway.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  E --> S[(SQLite in memory)]
  R[rules/*.json] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Query engine | SQLite in memory |
| State | In memory, kept for each page visit |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn detgit.api:app --port 8000
```

Open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions`. Without it the drafts come from the templates.

## Technical details

- **Rules:** the five starting rules are JSON files, each with a filter, a time window, tests and a playbook. A merged draft stays in memory. Values are passed to SQL as bound parameters.
- **Data:** 84 invented raw records from endpoint, network, cloud audit and sign-in feeds. One lacks required fields and goes to a dead-letter list.
- **Starting point:** five rules, two techniques without one, and five false alerts.
- **Privacy:** drafting sends instructions, field names, the event class, the detection request, an example rule and a network address to the gateway, not the log events.
- **State:** each page load gets a new random visitor id. The server keeps up to 500.
- **Not included:** streaming input, a full event schema, sign-in, and real response actions.
