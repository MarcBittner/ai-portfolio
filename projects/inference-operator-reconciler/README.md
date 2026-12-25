# A control loop for serving language models

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inference-operator-reconciler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs language models on rented graphics cards keeps asking: will this model fit,
which machine can take it, and what is still running after a failure? This app answers from a
request in plain English, and shows ranked fixes for prepared failures.

**Live demo: [inference-operator-reconciler.demo.tanglement.ai](https://inference-operator-reconciler.demo.tanglement.ai)**

The cluster, tenants and services are invented, and applying a change is simulated.

![The cluster, a drafted service and its dry run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inference-operator-reconciler/docs/main.webp)

## Try it

1. The request box holds a sample: a 70B model for the search team. Press **Draft the InferenceService**. You see the spec, the KV cache size, the chosen nodes, and who drafted it.
2. Type a name in the **approver name** box and press **Approve and apply**. The search quota counter goes up.
3. Press **Config: context length larger than the KV cache**. You see the error and three ranked fixes. The first switches to fp8, a smaller number format.
4. Press **Explain with the model**. A short note appears, or a fixed sentence with the reason.
5. Press **Tenant GPU quota exceeded**, **Fragmented capacity: no node has the GPUs**, **Hardware: GPU fell off the bus (Xid 79)**, then **Healthy rollout (must not alert)**. In turn: blocked at 18 of 16 GPUs, 15 A100 GPUs free but no A100 node has 8, one node turns red while its services are placed again, and no fault.

## What it does

| Part | What it does |
|---|---|
| Cluster | 52 GPUs on eight nodes in three pools, coloured by tenant, with quota counters |
| Say what you want served | Turns a sentence into a service spec |
| Dry-run, approve, apply | Shows the placement, then applies it |
| Break it | Five prepared situations with a diagnosis for each |
| Fix, explain, audit | Ranked fixes, a short note and a log of actions |
| Eval | Runs 60 injected cases against a pass mark |

## How the AI is kept honest

- **A value the rules pick up beats the model.** Fixed rules look for the model, tenant, context, concurrency and replicas in your text. The limit: they miss "two replicas" and "50 users at once", and read "1,500 concurrent" as 500.
- **The note is checked for digits.** The digits in a note are compared with the facts given to the model. The limit: numbers in words pass, so does a real number in the wrong place, and ".8" is read as 8.
- **A fix is planned before it is offered.** Each option goes through the same planner as a normal rollout. The limit: an option can miss the concurrency target, which its card shows.
- **A tensor-parallel group lands on one node or not at all.** That is why 15 free A100 GPUs can still fail to place a group of 8. The limit: the scheduler ignores network layout.
- **The first apply needs a name.** The draft is refused while the approver box is blank. The limit: the fix buttons send "oncall" when the box is empty, and no name is verified.

![A failed rollout with its ranked fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inference-operator-reconciler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Draft from text]
  D <--> M[Model, optional]
  D --> P[Planner: sizing, quota, placement]
  P --> S[Simulated cluster in memory]
  P --> F[Ranked fixes] --> N[Note]
  N <--> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m reconciler.evaluate
uvicorn reconciler.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` no model is called.

## Technical details

- **Sizing:** weights take 2 bytes per parameter, 1 with fp8, split across the group. Of each GPU's usable memory, 90% by default, what is left after the weights and a 2 GiB overhead holds the KV cache.
- **Planning:** check the spec, pick a parallel size of 1, 2, 4 or 8, check the tenant quota, then place. With no GPU type given, cheapest comes first.
- **Node loss:** evicted services are placed again on one GPU type.
- **Eval:** five kinds of case with 12 seeds each, scored on the diagnosed cause. It guards against regressions and says nothing about real clusters.
- **Privacy:** state is kept in memory for up to 200 browser sessions and is lost on restart. When a model is set, your request goes to that endpoint with your IP address if a proxy reports it, otherwise a browser session id.
- **Limits:** A100 cards are modelled without fp8. A model reply of an unexpected shape can end in a server error. There is no database, login or real cluster.
