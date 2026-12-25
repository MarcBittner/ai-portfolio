# Data Cluster Care Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-cluster-care-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A support team looks after the search, cache and message systems of client companies. These are
Elasticsearch, Redis and Kafka. This app shows which client is at risk, what to change, in what
order, what backing out would take, and which alerts are mostly noise.

**Live demo: [data-cluster-care-desk.demo.tanglement.ai](https://data-cluster-care-desk.demo.tanglement.ai)**

All clients and readings are invented.

![Four client platforms and the findings for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-cluster-care-desk/docs/main.webp)

## Try it

1. Open the page. It reads "3 of 4 client platforms need work" and opens **Larkspur Clinics**: a nearly full Redis that holds sessions and is allowed to evict them.
2. Press the **Tidewell Retail** row. The finding about consumers falling behind says unread Kafka messages start to be deleted in about 260 hours.
3. Press the **Bramblewick Freight** row, then **Build maintenance plan**. A snapshot comes first, the rehearsal reads 5 findings before and 0 after, and **Download playbook** saves an Ansible file.
4. In the box under the Readings heading, change the snapshot age from 97 to 2 and press **Re-run checks**. The snapshot finding is gone. Press **Reset readings** to put it back.

## What it does

| Part | What it does |
|---|---|
| Client table | State, error budget left, burn rate and days until disks reach 85% |
| Findings | Each problem with its evidence and a sentence on why it matters |
| Maintenance plan | One step per finding, with its precheck, change, check and back-out text |
| Playbook and client update | A YAML playbook when there are findings, and a message for the client |
| Readings | The open client's numbers as JSON, open to editing |
| Alert hygiene | A keep, tune or remove verdict from how often each alert needed action |
| Burn rate rule | A Prometheus alert on how fast the error budget is used |

## Why it is built this way

- **Rules in code decide what is wrong.** No model is used, and the health thresholds can be read in one file. The limit: the thresholds are fixed in code, not tuned to each client.
- **Each finding has its own step.** The plan is built from the findings of the readings you send. The limit: added disk space cannot be removed again, some steps have parts done by hand, and one only reads.
- **The plan is rehearsed on a copy.** The app applies the expected effect of the steps that have one and runs the checks again. The limit: this does not show the steps work on a real cluster. Edited readings can leave findings open, or make the plan request fail.
- **The playbook pauses before each step.** It asks the operator to confirm the precheck. The limit: the app does not run the playbook, and its host names are placeholders.

![A maintenance plan with its rehearsal result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-cluster-care-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> F[Invented clients and readings]
  A --> C[Health rules]
  A --> P[Plan builder]
  P --> C
  A --> S[Error budget, alerts, disk forecast]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Playbook | YAML written with PyYAML |
| Data | invented readings in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
cd projects/data-cluster-care-desk
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m clustercare
```

Open http://127.0.0.1:8080.

## Technical details

- **Input:** edited readings are checked against a field list per system. Unknown fields are refused, and so are topic and consumer group names outside a fixed pattern. The text "2" is accepted where a number is expected.
- **Error messages:** up to four refused fields are named under the box. A box holding a list shows an unreadable "[object Object]" message, and one holding null checks the stored readings.
- **Fixed figures:** on the page, error budget, burn rate, disk days and alert counts come from the invented data. Editing the readings can change the findings and the plan.
- **Burn rate rule:** it expects recording rules for the error ratio that you would have to define.
- **State:** the app stores nothing a visitor sends, so one visitor's edits do not reach another.
- **Tests:** pytest covers thresholds, step order, the plans for the stored readings and some refused input.
- **Not included:** reading live clusters, sign-in, approvals and running the playbook.
