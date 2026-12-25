# Security agents with a human approval gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A security team wants software agents to sort threats and draft packages for the operations
desk, but not to publish on their own. This app runs such agents on invented companies, shows
their steps and holds each publish for approval.

No live demo is running. Run it on your machine with the commands below.

The companies, hosts, indicators and approvals are invented.

![An agent run with its steps, ranked exposures and approval gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-agent-control-plane/docs/main.webp)

## Try it

1. On **Run agents**, leave **Agent** on the SOC briefing agent and press **Run agent**. You see a guardrail card with one quarantined feed item, the steps, the ranked exposures and the briefing text.
2. Set **Agent** to the hunt package agent and **Exposure** to `EXP-AUR-002`, then press **Run agent**. An approval is pending and **Approve and publish** is greyed out.
3. Set **Role** to `responder` and press **Approve and publish**. One entry appears under **Published outbox**.
4. Set **Role** to `tenant-admin`, open **Configure agent**, press **Load insecure preset**, press **Next** three times, then **Validate and save**. The configuration is refused with its reasons.
5. Open **Permissions** and press **Probe access**. With **Tenant** unchanged, the default target is another company, so it is denied and logged.

## Screens

| Screen | What it does |
|---|---|
| Run agents | Runs an agent and shows its steps, approval, outbox and threat feed |
| Configure agent | Four-step form for an agent's modules, tools and guardrails |
| Permissions | Role table, access probe and audit log |
| Deploy | Shows a hosted or an on-premise configuration profile |
| Eval | Runs eight built-in checks |

## How the AI is kept honest

- **Publishing is a separate step.** A run adds nothing to the outbox, and an `analyst` cannot approve its request. The limit: the role is a header sent by the browser, and after 60 requests in one company new ones share an id, so approving one can publish another.
- **Listed injection phrases quarantine a feed item.** Its description is replaced before an agent reads it, and its structured pattern is kept. The limit: the check is eight patterns, so a reworded instruction passes.
- **A model briefing is checked against the facts.** Pattern checks look for new ids, new figures and a few action words, and a flagged reply is swapped for the template. The limit: a figure written with a comma, or a word wrapped in underscores, can pass.
- **The audit log is a hash chain.** Changing an entry's action or detail without recomputing the hashes breaks verification. The limit: the hash has no key, and dropping the newest entries is not detected.
- **The server checks a configuration.** A write tool without approval, or threat intel without quarantine, is refused. The limit: a saved agent with a new id does not stage a publish.

![The configuration form refusing an unsafe agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-agent-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[TypeScript page] --> A[api.py: FastAPI]
  A --> O[agents.py: runs, approvals, audit]
  O --> P[permissions.py]
  O --> G[guardrails.py]
  O --> C[config.py]
  O --> D[domain.py: invented data]
  O --> L[llm.py]
  L -->|optional| M[Model gateway]
  A --> E[evalrun.py]
  A --> C
  A --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | TypeScript 5.7.2, compiled to plain modules |
| Data | Python objects in memory |
| Tests | pytest and the Node test runner |
| Container | A Dockerfile that builds the page and serves it |

## Run it

Needs Python 3.11 or newer and Node 22. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm run build && npm test && cd ..
pytest -q
uvicorn exposure_agents.api:app --port 8080
```

## Technical details

- **Data:** three companies with four exposures each, and a feed of six indicators, one of them hostile.
- **Score:** severity times asset criticality, times 1.2 if the asset faces the internet and 0.8 if not.
- **Model:** set `LLM_GATEWAY_URL` to let the briefing agent ask a model for wording, when its model setting is `gateway`. With the default agent settings, a gateway HTTP error or a refused connection gives the template.
- **Identity:** the tenant, role and name come from request headers. There is no sign-in.
- **State:** runs, approvals, outbox and audit live in memory, shared by all visitors, and are lost on restart.
- **Deploy tab:** it prints configuration. It does not set up databases, identity or feeds.
- **Tests:** ranking, roles, configuration rules, reply checks, tenant separation, approvals and the API.
- **Not included:** a real identity provider, feed polling or a connection to any security tool.
