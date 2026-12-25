# Quorum-Safe Storage Operator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quorum-safe-storage-operator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A store that keeps three copies of your data can lose a server or a data center, and the quick
fix is sometimes the one that destroys data. This app lets an AI suggest a recovery plan,
checks the plan step by step in code and waits for a person to approve it.

**Live demo: [quorum-safe-storage-operator.demo.tanglement.ai](https://quorum-safe-storage-operator.demo.tanglement.ai)**

The clusters and data are invented and simulated. No real Kubernetes or database runs.

![A failure drill with its members and a checked recovery plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quorum-safe-storage-operator/docs/main.webp)

## Try it

1. The page opens on a data center going dark. Press **Load the tempting plan**. Forcing a new cluster from the survivor is refused: it is missing 40 acknowledged writes.
2. Press **Ask the AI for a plan**. You see each model attempt and where the final plan came from. A small model can take a while.
3. Type a name in the `your name` box and press **Approve and apply**. The cluster view updates and an audit hash appears.
4. Press **A volume dies** or **Upgrade 3.5 to 3.6**, write your own steps in the box and press **Check this plan**.
5. Press **force-when-stuck**, then **Ask the AI to review this code**. The drills show it losing acknowledged writes in one case and upgrading out of order in another.

## What it does

| Part | What it does |
|---|---|
| Pick a failure | Seven drills, with the members, sites and the resource as text |
| Get a plan, then check it | A plan from the model, the tempting plan or your own of up to 14 steps, with verdicts up to the first refusal |
| Approve and apply | Applies an accepted plan to the drill and returns a chained audit entry |
| Review the code an assistant wrote | Three recovery rules run through the drills with the gate off |
| Eval (runs offline, same code as the tests) | Results of the searched and tempting plans and the three rules |

## How the AI is kept honest

- **The model proposes, the gate checks the plan.** A step is refused if it would lose acknowledged writes, make a second cluster or stop quorum. The `upgrade` step is also refused out of order. The limit: this is a simplified model of a store where an upgrade has no downtime, a `rebuild` installs the new version without that order check, and fencing is assumed to work.
- **A model plan is used only if it reaches the wanted state.** A refused plan gets one retry with the reason, then a plan found by search is shown and labelled. The limit: some malformed model replies fail the request.
- **Approval needs a name, and the gate runs again.** The server refuses an empty name and a refused plan. The limit: the name is not verified, and an accepted plan may be only part of a recovery.
- **Recovery code is judged by running it.** Each rule runs through the drills, whatever its comments say. The limit: a failure the seven drills do not include is not tested.

![A recovery rule that loses acknowledged writes in one drill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quorum-safe-storage-operator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner]
  P -. plan or review .-> M[Model gateway]
  P --> G[Gate and search]
  A --> G
  G --> W[Simulated store state]
  A --> R[Recovery rules and drills] --> W
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, no database |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/quorum-safe-storage-operator
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m qsop.evaluate
uvicorn qsop.api:app --port 8080
```

## Technical details

- **Actions:** restart, rebuild, sync, promote, transfer, upgrade, wait, fence and force-recover. Model text is scanned for these; other words are ignored.
- **Layout:** the declared placement is two members in one site and one in another, with a spare third site. Losing the larger side stops writes.
- **Search:** breadth-first over steps the gate accepts, up to ten steps deep.
- **Resource:** the page renders a `StorageCluster` object, and `deploy/crd.yaml` defines it. No controller watches a cluster.
- **Privacy:** no sign-in. The model gets the drill state or the rule source, plus the caller's address. A retry also sends its earlier plan and why it fell short. Audit entries are held in memory.
- **Limits:** one write counter per member, with no terms or diverging logs. An apply does not change the drill for the next visit.
- **Tests:** they cover the recovery and tempting plans, the gate, the rules and the model fallback.
- **Not included:** a real consensus protocol, a running operator or persistence.
- **No model:** the page says the model is unavailable and shows the searched plan.
