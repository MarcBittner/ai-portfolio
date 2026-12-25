# Site Integration Assistant for Data Centers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dc-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Connecting a customer's cooling and power equipment to monitoring software can stall on a silent
device or an unknown model. This app plans the work for a site, checks the proposed setup against
recorded readings and network settings, and suggests why a device does not answer.

**Live demo: [dc-copilot.demo.tanglement.ai](https://dc-copilot.demo.tanglement.ai)**

All sites, addresses and readings are invented.

![A blocked integration with its failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-integration-copilot/docs/main.webp)

## Try it

1. Press **1. Harbor: build the integration**. A clean site: tasks with owners, risks with their sources, and the status READY.
2. Press **2. Northfield: why are the PDUs silent?** PDUs are power distribution units. The status is BLOCKED, and the diagnosis names a firewall drop and the rule to ask for.
3. Press **3. Lakeside: unknown chiller model**. The model is not in the device library, so the register scaling is inferred from samples and, with the model box off, marked "inferred".
4. Press **4. Show the eval**. The page shows results for each cause and which causes the rules mix up.

## What it does

| Part | What it does |
|---|---|
| Plan and risks | Tasks with owners, and risks taken from site notes, device list and network settings |
| Integration artefact and validation | A point map for each device, with a range check on readings and a network path check |
| Diagnose | A likely cause and a fix for a silent device |
| Eval | Labelled logs, broken setups and expected risks |

## How the AI is kept honest

- **Code decides readiness.** READY needs at least 3 samples per point, scaled values inside the range and a passing network path check. The limit: the path is not tested on a live network.
- **A model scaling proposal faces the range check.** A factor from a fixed list, sent in the expected JSON shape, replaces the inferred one and then is checked like the rest. The limit: a wrong factor that leaves readings in range passes, and one that does not blocks the site.
- **Code picks the cause.** Log patterns decide it, in a fixed priority order. The limit: a success line can mark a log healthy although other lines show failures.
- **Model wording is screened lightly.** A field note is kept if its text contains, even inside a longer number, an IPv4 address from the evidence or digits that follow a colon there, such as a port or part of a time. The limit: its text can still contradict the cause shown above it.

![A diagnosis with its evidence lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-integration-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Planner]
  A --> I[Builder and validator]
  A --> D[Log diagnosis]
  A --> E[Eval]
  P --> S[Invented site data]
  I --> S
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Data | invented sites built in code, no database |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
cd projects/datacenter-integration-copilot
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

Open http://127.0.0.1:8021.

## Technical details

- **Your own log:** type packet-summary lines into the box and press **Diagnose**.
- **Scaling guess:** for an unknown model the app tries fixed factors and, of those that fit the range for that kind of reading, keeps the one nearest its middle. If none fits, it uses 1. It needs confirming on site.
- **Model option:** it is a tick box, off at first. With it on, site facts, readings or evidence lines can go to the gateway, with the visitor's address.
- **Gateway limit:** a limit reply from the gateway makes the model summary request fail.
- **Eval:** the cases were written with the rules, so it guards against regressions; it is not a benchmark.
- **Not included:** live polling, writing to any device, and applying firewall changes.
