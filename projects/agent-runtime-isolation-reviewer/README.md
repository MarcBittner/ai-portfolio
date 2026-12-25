# Reviewing whether AI agent code runs safely on a hosting platform

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that runs other people's AI agents must keep one from reaching another, and keep them
fast to start. This demo reviews a list of compute pools, finds the problems, and has a person
approve each fix.

The hosted demo is switched off. Run it on your own machine with the commands under Run it.

All pools are invented.

![Findings ranked by priority](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-runtime-isolation-reviewer/docs/main.webp)

## Try it

1. Open the local page and press **Analyze the sample**. Six pools load and nine findings appear.
2. Press **Explain** on a finding. A short explanation appears with a label.
3. On the internal-tools container finding type your name, press **Approve**, then **Apply (simulated)**. The finding goes and the **Audit** tab shows two entries.
4. Look at the same finding for agents-sandbox. It is blocked, because a small virtual machine would make it start too slowly.
5. Open the **Eval** tab to see each rule scored against hand-written answers.

## What it does

| Part | What it does |
|---|---|
| Findings | Problems ranked by priority, each with a fix |
| Data | The pools under review |
| Audit | Approvals, rejections and simulated applies |
| Eval | Precision and recall by rule, and fixes checked again |
| Bring your data | Reviews a JSON list that you paste |

## How the AI is kept honest

- **Rules find the problems, the model only explains.** Findings and priorities come from plain functions. The limit: the rules check values in the list, not a running platform.
- **A fix is checked before it is applied.** The changed list is reviewed again, and it must clear the finding without creating a new one. The limit: nothing outside the list is changed.
- **A fix that breaks the start target is blocked.** Moving to a microVM adds 150 ms, so approval is refused if that passes the target. The limit: 150 ms is a fixed assumption.

![A blocked move to a microVM](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-runtime-isolation-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Rules]
  A -->|explain| M[Model gateway, optional]
  M --> G[Number check]
  A --> S[Session: approve and apply]
  S --> L[Hash-chained audit]
  A --> E[Eval]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| State | In memory, one review per page session |
| Model | Optional, through a gateway address you set |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn runtimegate.api:app --port 8030     # http://127.0.0.1:8030
pytest -q
python -m runtimegate.evaluate              # rewrites eval-report.md
```

Set `LLM_GATEWAY_URL` to have a model write the explanations.

## Technical details

- **Rules:** untrusted code in a container, untrusted workload with open egress, cold start above target, a single region, more than 20 image layers with no build cache, and deployments that are not durable.
- **Input:** a JSON list of pools with name, isolation, trust, start times, egress, regions, layers, cache and durable deploys. Values are not checked against an allowed list.
- **Limits:** a pasted list is limited to 500 pools, each analysis allows 30 explanations and 200 sessions are kept.
- **Audit:** each entry hashes the one before. The app does not verify the chain on screen, and approver names are not authenticated.
- **Privacy:** with the model on, the finding, including the pool name, is sent to the gateway with your network address.
- **Tests:** they call no model.
- **Not included:** any change to real infrastructure.
