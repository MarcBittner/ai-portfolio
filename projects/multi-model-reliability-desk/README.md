# Reliability review for an app that relies on several AI providers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-model-reliability-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When an app depends on outside AI services, one outage or one heavy customer can take it down.
This app reads a description of the service and its recent errors, then says what is wrong,
with a proposed settings change or an action for a person.

**Live demo: [multi-model-reliability-desk.demo.tanglement.ai](https://multi-model-reliability-desk.demo.tanglement.ai)**

The service, providers, organizations and traffic are invented.

![The review of a provider outage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-model-reliability-desk/docs/main.webp)

## Try it

1. The page opens on **1. Review** with the provider outage loaded. You see burn rates, budget used, a failover timeline and findings, each marked as a config change or an operator action.
2. Press **2. After the config fixes**. You see the chain again with the changed settings.
3. Press **1. Review**, then "3. Healthy service (control)". There is no finding.
4. Press **Bring your service**, then **Start from the current service**. Edit the text and press **Review this service**.
5. Press **Eval** to see the checks scored against stored answers.

## What it does

| Part of the page | What it does |
|---|---|
| Review | Burn rates, budget, chain availability, failover timeline and findings |
| Bring your service | Reviews a service description you paste in YAML |
| Eval | Compares finding codes with stored answer keys, including a healthy control |

## How the AI is kept honest

A model is optional and writes only the status note. The findings come from plain code.

- **The note does not decide the findings.** The review runs first and the model gets a summary of it. The limit: the note's advice is the model's own wording and is not checked.
- **The note is checked for digit runs.** A digit run that the summary lacks brings up the template instead. The limit: units and meaning are not checked, so a burn rate can be called a percentage.
- **A config fix is tried before it is marked.** Its change is applied to a copy and the checks run again. The limit: the check reads the document, not a running system.
- **Providers in one family count once.** Chain availability multiplies the failure rates of the separate families. The limit: that assumes the families fail independently.

![The settings after the config fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-model-reliability-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Service YAML] --> V[Validate] --> C[Checks] --> F[Findings]
  F --> P[Config patches] --> R[Run checks again]
  C --> S[Summary facts] --> M[Optional model] --> K[Digit check] --> N[Status note]
  S --> N
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Python code, with no database |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8080.

```bash
cd projects/multi-model-reliability-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/uvicorn reliab.api:app --port 8080
```

## Technical details

- **Burn rate:** the error share over a window divided by the share the objective allows. The paging and ticket limits are in `model.py`.
- **Deadline:** each provider starts when the earlier ones have timed out. It is marked as fitting if that start plus its slow-case latency is within the deadline. Its own timeout is not compared.
- **Organizations:** findings cover a missing usage limit, a peak over the limit, and a large share of capacity.
- **Input:** the pasted document is size limited and its main fields are checked. Some malformed values cause an error instead of a message.
- **Data:** hourly synthetic counts, not a metrics backend.
- **Not included:** no sign-in, and none of the providers in the document is called or changed.
