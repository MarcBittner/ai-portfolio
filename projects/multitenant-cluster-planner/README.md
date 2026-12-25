# Which tenants can share one Kubernetes control plane

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multitenant-cluster-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several teams share one GPU cluster until the shared parts run short. This app reviews
eight tenants, finds what is over its limit, and proposes moves that a person approves
before anything changes.

**Live demo: [multitenant-cluster-planner.demo.tanglement.ai](https://multitenant-cluster-planner.demo.tanglement.ai)**

The tenants, their loads and the prices are invented.

![Findings and proposed changes after Analyze](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multitenant-cluster-planner/docs/main.webp)

## Try it

1. Press **Analyze**. Five findings appear, with four proposed changes, each showing a diff and what it would disrupt.
2. Press **Apply (simulated)** on the first change. It is refused. Press **Approve**, then **Apply (simulated)**, on each of the four. The findings drop to none.
3. Press **Try an oversized change (all 8 tenants to hosted control planes)**. Then press **Approve** on it: it is refused, with the reasons.
4. Open **Decision record** and press **Draft the decision record**. A table of moves appears with the text, and a line says where the text came from.
5. Open **Eval** to see the planner scored against a hand-written answer key.

## Screens

| Screen | What it does |
|---|---|
| Cluster | Lists the tenants. Press one to compare four isolation models and their cost |
| Findings and changes | Shows each problem with its evidence, and each change with its diff and gate result |
| Decision record | A computed table of moves, with a short written rationale and risks |
| Eval | Scores the planner against the answer key, with a floor for each row |
| Audit log | Lists what you analyzed, proposed, approved and applied |

## How the AI is kept honest

- **Code decides and the model writes prose.** Load, etcd size, GPU quota, cost and the table of moves are arithmetic. The model only writes the rationale and risks.
- **Model text is checked before it is shown.** A check compares its numbers with the prompt and looks for a claim that cost falls. It is narrow: some wrong figures and wordings pass.
- **Approval comes before apply.** An unapproved change is refused. Apply is a simulation that edits your session's copy of the cluster.
- **A large change is blocked.** One change may touch at most two tenants, 35% of pods and 25% of GPUs. The gate judges each change alone, so several small ones can follow each other.
- **The score shows where it disagrees.** The planner matches 87.5% of the labelled models, above a floor of 85%. The page names the miss.

![The oversized change blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multitenant-cluster-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> D[Detectors and planner]
  D --> G[Blast radius gate]
  A --> E[Eval against answer key]
  A --> P[Decision record]
  P -->|optional| L[Model gateway]
  L --> C[Number and cost check]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| State | In memory, one copy per browser |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/multitenant-cluster-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m clusterplan.evalrun
uvicorn clusterplan.api:app --port 8080
```

Then open http://127.0.0.1:8080. The eval command exits with an error if a score is under its floor.

## Technical details

- **Tenant models:** a namespace in the shared control plane, a virtual cluster, a hosted control plane on dedicated nodes, or a cluster of its own. A virtual cluster keeps 10% of API calls and 30% of objects on the host.
- **Limits used:** host API capacity of 1600 queries a second, etcd quota of 2048 MiB with an alert at 85%, and 96 GPUs.
- **Cost:** control plane only, at $0.03 per vCPU hour and $0.004 per GiB hour.
- **Without a model:** with no gateway set, the record uses a built-in text.
- **Sessions:** state is lost on restart, and only the 200 most recently used sessions are kept.
- **Not included:** a real cluster, sign-in, or any change outside the app's memory.
