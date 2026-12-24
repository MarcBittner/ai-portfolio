# Managed Cluster Lifecycle Controller

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://managed-cluster-lifecycle-controller.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team that rents out Kubernetes clusters from a shared pool of machines must upgrade them
without taking customers' work down. This app models that control plane. You ask for a
change in plain words, see a trial run of it, approve it and watch it happen.

**Live demo: [managed-cluster-lifecycle-controller.demo.tanglement.ai](https://managed-cluster-lifecycle-controller.demo.tanglement.ai)**

The fleet, tenants and clusters are invented. No real Kubernetes is involved.

![The control plane screen with clusters, the reconcile log and an upgrade proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-cluster-lifecycle-controller/docs/main.webp)

## Try it

1. Press **upgrade agents-prod to 1.31**. A card marked high risk shows the trial run: 29 reconcile steps and at most 1 extra machine.
2. Press **Approve as human:oncall**, **Apply (set the spec)**, then **Run reconcile until settled**. The agents-prod cluster ends Running on 1.31, and the log lists each node change.
3. Press **Reset**, propose and approve again, apply, then press **Inject: fleet has no free hosts** and reconcile. The cluster shows Blocked with the reason UpgradeBlocked. Press **why is agents-prod stuck** for advice, then **Clear it** and reconcile again.
4. Press **Reset**. Under "Try to break it", press **Approve as an agent**. The answer is agent_cannot_approve.
5. Press **Eval** to see the scored checks and the random soak runs.

## Screens

| Screen | What it does |
|---|---|
| Control plane | Clusters, reconcile log, operator agent, fault injection and forbidden-action buttons |
| Eval | Scores for the agent, the admission rules and the controller scenarios, plus the soak runs |

## How the AI is kept honest

A rule parser reads each request. The model is optional.

- **The agent proposes, and a different name has to approve.** The agent code makes proposals and does not call approve or apply. Approval needs a name that starts with `human:` and differs from the requester's. The limit: there is no sign-in, so a caller can type any such name.
- **The plan comes from the real controller.** The trial run copies the fleet and runs the same reconciler on the copy. The limit: it shows the fleet as it was when you asked. A fault injected later can still block the upgrade.
- **The model does not choose the change.** Whatever it answers, the rule parse is used. A text filter drops some briefings, for example one saying "low risk" or one with digits that are not in the facts. The limit: other wording or spacing and numbers spelled as words pass, and some wrong-shaped replies fail the request.
- **A request without a known verb gets no change.** "make it faster" produces no proposal. The limit: the parser matches verbs and cluster names as pieces of text, so "do not upgrade agents-dev to 1.31" is still read as an upgrade.

![An upgrade blocked because the fleet has no free machine](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-cluster-lifecycle-controller/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Rule parser agent]
  P --> G[Admission and approval gate]
  A --> G
  G --> D[Trial run on a copy]
  G --> W[In-memory fleet and reconciler]
  D --> W
  P -. optional .-> M[Model gateway]
  A -. optional briefing .-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, no database |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus the eval gate and ruff |

## Run it

Needs Python 3.11 or newer and git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/managed-cluster-lifecycle-controller
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m lifecycle.evaluate
uvicorn lifecycle.api:app --port 8080
```

## Technical details

- **Cluster model:** a cluster has a wanted version and node pools, each with a size and a minimum of ready nodes. A reconcile loop moves the fleet toward the wanted state.
- **Upgrades:** one minor version at a time. An upgrade of a pool with no slack first adds a surge node, and with no free machine it stops at that pool. Other pools may already have been upgraded.
- **Gate:** checks run when a change is proposed and again when it is applied. They include version rules, pool floor and ceiling, and a typed name to delete a protected cluster.
- **Deleting:** the app refuses a delete applied under a name that starts with `agent:`; other spellings pass. It also does not refuse an agent applying an approved upgrade or resize sent straight to the API.
- **Agent:** it knows upgrade, scale, delete and status requests. Creating a cluster exists in the code and the eval, not in the page or API.
- **Privacy:** no sign-in. The page gives each browser its own fleet, and either tenant can be picked. API calls without a session header share one fleet.
- **Data:** a fixed starting fleet of 40 machines with two tenants.
- **Not included:** no real Kubernetes API server, etcd or networking. The reconciler models the lifecycle only.
