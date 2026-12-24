# Operations assistant for a game build farm

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://build-fleet-ops-assistant-wwe.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A studio's game builds are slow and failing, and each error on its own does not say why. This
app groups a day of builds by root cause, proposes a change for each cause and shows how much
of the farm the change would touch.

**Live demo: [build-fleet-ops-assistant-wwe.demo.tanglement.ai](https://build-fleet-ops-assistant-wwe.demo.tanglement.ai)**

The farm and its builds are generated and invented, and applying a change only simulates it.

![Farm numbers and the root causes found in the builds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/build-fleet-ops-assistant-wwe/docs/main.webp)

## Try it

1. Press **Analyze build farm**. Farm numbers for a day of invented builds appear, with five root causes under them.
2. On the first cause, tick **simulate a wrong model answer** and press **Explain**. The wrong text is caught and the template text is shown.
3. Open **Proposed change** on that cause, press **Approve**, then **Run simulated apply**. The projected numbers move.
4. Open **Proposed change** on the queue cause. **Approve** on the full change is refused; its canary of four builders can be approved.
5. Open **Handover** and press **Write handover note**, then look at **Eval**.

## What it does

| Part | What it does |
|---|---|
| Console | Farm numbers, root causes, proposed changes with approve, reject and apply |
| Farm | Pools and builders, coloured by their failed builds |
| Handover | A shift note built from the findings and the change states |
| Eval | How often planted problems are found on regenerated farms |
| Audit and ops | A log of actions and a few counters |

## How the AI is kept honest

- **Code finds and sizes the causes.** Groups, counts, minutes and blast radius are computed. A model, where one is set, is asked for wording and a suggested change.
- **Model text gets a partial check.** Spelled-out numbers, advice and package names get through it.
- **A large change cannot be approved whole.** The server refuses above a quarter of the farm and offers the first four builders.
- **Apply needs an approval.** Apply is a simulation that moves projected numbers. There is no sign-in, so anyone who can call the app can approve.
- **Scattered errors are left out.** An error counts as a cause when at least 5 builds and 60% of one group share it. A real problem spread thinner would be missed.

![A proposed change with its diff and the share of the farm it touches](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/build-fleet-ops-assistant-wwe/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py]
  E --> N[analyse.py: group and size]
  E --> P[plan.py: changes and limit]
  A --> S[store.py: approvals and log]
  E --> V[verify.py: check model text]
  E -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own browser script |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Generated from a seed; approvals and log in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key. One test that looks for the page title fails.

```bash
cd projects/build-fleet-ops-assistant-wwe
pip install -e ".[dev]"
pytest -q
python -m buildops.evaluate
uvicorn buildops.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser. Set `LLM_GATEWAY_URL` before starting to use a model.

## Technical details

- **Data:** 24 builders in four pools. Five problems are planted at places that depend on the seed, with a few one-off failures as noise.
- **Other causes:** a slow pool shows up through its cache hit rate or its p95 queue wait against the other pools.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. Some odd reply shapes fail the request.
- **Privacy:** with a gateway set, the computed facts and a visitor address from the request go to it.
- **Eval:** 4 development and 4 held-out seeds, plus farms with no problem and a few wrong texts. The same author planted the problems and wrote the analysis, so it says nothing about unknown failures.
- **Shared state:** visitors share the proposals, and an approval cannot be taken back until a restart.
- **Limits:** the changes are example text. Nothing is run against a real build server or host.
