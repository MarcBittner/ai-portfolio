# Data Center Build-out Tracker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://datacenter-buildout-tracker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Someone building out data centers needs to know which site will be late, which has too little power
margin, and what to change first. This app works that out for three sites, proposes changes and
holds them for approval.

**Live demo: [datacenter-buildout-tracker.demo.tanglement.ai](https://datacenter-buildout-tracker.demo.tanglement.ai)**

All sites, orders and vendors are invented.

![Three sites with their schedule, power and racks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-buildout-tracker/docs/main.webp)

## Try it

1. Open the page. Frankfurt is 6 days late, and Singapore is over its power limit.
2. Press **Analyze**. The page lists five problems with their numbers, and five changes.
3. On the first change press **Apply (simulated)**. It is refused for lack of approval. Press **Approve**, then **Apply (simulated)**. The first problem goes away.
4. Press **Reset**, then **Try an oversized change (re-source every open purchase order)**. The change is marked blocked, and **Approve** is refused.
5. Press **Weekly brief**, then **Draft the weekly brief**. With no model, or a normal model reply, computed tables appear with a short text and a line saying where it came from.

## What it does

| Part | What it does |
|---|---|
| Sites | Ready dates, power, racks and purchase orders for each site |
| Status feed | Nine messages labelled delay, damage, ok or info |
| Findings and changes | The problems, then changes with a diff and how much each one touches |
| Weekly brief | Computed tables and a short written summary |
| Eval | Scores the tracker against a hand-written answer key |
| Audit log | Analyses, proposals, approvals and applied changes |

## How the AI is kept honest

- **Code finds the problems.** Dates, power and uplink ratios are arithmetic. The model labels feed messages and writes the brief. The limit: its labels do not change the sites, which use keyword rules.
- **A change is applied only after approval.** Without it the request is refused. The limit: the apply step is a simulation, there is no sign-in, and changes are not rechecked against each other.
- **A gate blocks large changes.** A change is blocked for touching more than 3 racks, 20% of fleet cores or 15% of open order value, with percentages rounded to one decimal. The limit: each change is judged alone.
- **Model brief text is screened.** The check looks for figures and site codes such as fra1 that the model was not given, and for a late site left out. The limit: it misses some figures, and a wrong statement in plain words can pass.

![A change blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-buildout-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Session state]
  S --> D[Problem detectors]
  S --> P[Planner and gate]
  A --> F[Feed reader]
  A --> W[Brief writer]
  F -->|optional| M[Model gateway]
  W -->|optional| M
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
cd projects/datacenter-buildout-tracker
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m buildout.evalrun
uvicorn buildout.api:app --port 8080
```

Open http://127.0.0.1:8080.

## Technical details

- **Schedule:** a site is ready 12 days after its last order arrives. The status date is fixed, so the numbers repeat.
- **Power:** phase 1 racks must not exceed 80% of one feed, so the other feed can carry the site.
- **Uplinks:** the limit is 3 to 1. Added uplinks use free spine ports.
- **Planner:** it clears the seeded problems with a change for each. It is not proved to find the smallest change.
- **Same order twice:** through the API, two proposals for one order can both be applied, which adds the price premium twice.
- **State:** kept in memory for up to 200 browser sessions and lost on restart. **Analyze** replaces the change list, so an unapplied approval is lost.
- **Model:** the feed messages or the computed figures go to the gateway, with the visitor's address. Its offline tier counts as no answer. A reply with null content makes the request fail.
- **Eval:** the answer key and the rules were written together, so it guards against regressions; it is not a benchmark.
