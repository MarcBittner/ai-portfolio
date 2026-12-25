# Node rotation promotion desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://node-rotation-promotion-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Patching the machines under a Kubernetes cluster means replacing each one while the service
stays up. This app shows what would break, rehearses the replacement on a staging cluster,
and lets the same change reach production only when its checks pass.

**Live demo: [node-rotation-promotion-desk.demo.tanglement.ai](https://node-rotation-promotion-desk.demo.tanglement.ai)**

The clusters and services are invented and simulated. No real cluster is touched.

![A promotion blocked by problems that staging did not show](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/node-rotation-promotion-desk/docs/main.webp)

## Try it

1. Press **1. Force-drain staging**. This is the shortcut: pods are killed without waiting for new ones. The page lists each service and how long it was down.
2. Press **2. Rotate staging properly**. Pods move one at a time, but one service still goes down and another returns errors.
3. Press **3. Fix what staging showed**. The fixes go into the change and staging replaces its 3 nodes with no outage or errors.
4. Press **4. Try to promote**. The page says it was not promoted: production has two problems that staging did not show.
5. Press **5. Fix production's problems**. The change gets a new id, staging rotates it again, and the promotion passes.

Then tick **someone hand-edited production with kubectl** and press **Approve and promote**. The drift check blocks it.

## What it does

| Part | What it does |
|---|---|
| What would break the rotation | Problems per environment, each with a fix you can tick |
| Rotate and force-drain | Seconds of outage or errors per service, with a step log |
| Brief the approver | A summary of one environment, from a model if one is connected |
| Promote staging → production | Five checks: same change rotated, staging clean, production clear, no drift, second person |
| The Git change | The values file for staging and production, before and after |
| Check your own cluster | Paste a cluster of 2 to 12 nodes as YAML to see problems found and a simulated rotation |
| Eval | 8 hand-labelled clusters compared with what the code finds |

## Why it is built this way

- **Code decides the gate, the model writes the brief.** Problems, rotation and checks are plain functions with tests. A model reply with a run of digits that the facts lack is replaced by a fixed template. Other wrong statements can get through.
- **The change has a content id.** It is a hash of both values files, so a change to either file gives a new id. The browser reports which id staging rotated, and the server does not record it.
- **Production gets its own preflight.** Node count, node size, disruption budget and zone rule differ there. The cluster model is small: replicas, budgets, CPU, start-up time, probes, zone-bound volumes and surge.
- **The author's name cannot approve.** The check compares the two names and ignores case. There is no sign-in, so it does not prove who typed the name.

![The problems found in staging and production, with their fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/node-rotation-promotion-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Single web page] --> A[FastAPI app]
  P[platform.yaml] --> E[Rotation engine]
  A --> E
  E --> G[Promotion gate]
  A -->|facts from the engine| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML file with inline scripts |
| Data | One YAML file of two environments, no database |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/node-rotation-promotion-desk
pip install -e '.[dev]'
pytest -q
uvicorn noderot.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Rotation.** With a surge of one, a new node is added, the old one is cordoned, then pods are evicted one at a time. For a service with two or more replicas, a disruption budget that allows no eviction stops the run. A new node takes 120 seconds to start in the model.
- **Force-drain.** Each service is counted down for the node start time plus its own start time.
- **Not real.** The cluster, the sync to Git and the drift are simulated. The app does not call a Kubernetes API.
- **Data.** The built-in staging and production come from [platform.yaml](src/noderot/envs/platform.yaml): a shared base plus changes per environment.
- **Model.** Without a gateway, the brief is the template and the page says so.
- **Privacy.** When a gateway is set, the visitor's forwarded address is sent with the brief request.
- **Not included.** Sign-in, stored history, a live cluster.
