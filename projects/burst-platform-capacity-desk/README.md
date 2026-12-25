# Burst platform capacity desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://burst-platform-capacity-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Payment traffic can jump several times over, and one layer of the platform gives way first.
This desk models which one, turns a short service spec into infrastructure code, and
shortens a slow delivery pipeline.

**Live demo: [burst-platform-capacity-desk-demo.tanglement.dev](https://burst-platform-capacity-desk-demo.tanglement.dev)**

All numbers are invented, and no language model is used.

![The capacity tables for a payday burst, before and after the changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/burst-platform-capacity-desk/docs/main.webp)

## Try it

1. Leave **Scenario** on **payday** and press **Run the burst**. The database is saturated because 46% of writes land on one range. After the listed changes each layer is under the saturation line.
2. Pick **outage-retry-storm** and press **Run the burst**. The API pods reach their node limit and stay at 98%, and the page says to add load shedding and retry budgets.
3. Press **Render and check**. You get a Terraform module call, the same call in Pulumi, and four policy checks that pass.
4. In the spec, change the owner from `ledger` to `ops` and press **Render and check** again. The **owner-known** check fails and the policy is refused.
5. Press **Optimise the pipeline**. With a shard target of 3, the longest path drops from 30.8 to 9.6 minutes.

## What it does

| Part of the page | What it shows |
|---|---|
| Burst traffic | Load, capacity, utilisation and a latency figure for five layers, then the changes and the result |
| One spec, two infrastructure languages | Policy checks, a Terraform module call, a Pulumi call and the pieces the platform would own |
| CI/CD | Stage times before and after caching and splitting tests into shards |

## Why it is built this way

- **Load divided by capacity names the bottleneck.** Each layer has its own capacity formula, and the page names the layer with the highest ratio before any change. The limit: this is arithmetic, not a cluster simulation, and the share of traffic reaching each layer is fixed.
- **A hot key is fixed by changing the key.** While one range takes 46% of writes, adding database nodes does not raise capacity, so once the database reaches 70% the plan switches to a hash-sharded index. The limit: the 46% is a constant in the model.
- **Policy is checked with the rendering.** Four rules cover owner, consumer count, replica count and public access to a database. The limit: a spec refused by these rules is still rendered, and the `cpu` and `memory` strings are copied into the code unchecked.
- **Test shards are sized from a time target.** With the default target of 3, unit and integration tests are each split until a shard meets it, counting 0.4 minutes of overhead. The limit: stage times are typed in, not measured from a real pipeline.

![The result of a retry storm, with pods still at their limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/burst-platform-capacity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Capacity model and plan]
  A --> S[Spec checks and renderers]
  A --> P[Pipeline path and shards]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Python dictionaries in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://localhost:8023.

## Technical details

- **Capacity:** 900 requests per second at baseline. Scenarios multiply it by 1, 4, 9 or 14, and 62% of requests reach the database, the message topic and the workflow workers.
- **Plan:** a layer at 70% utilisation or above gets a new key, more consumers and if needed more partitions, or more nodes, shards or workers, up to a configured maximum.
- **Latency:** the p99 column is a formula from utilisation. From 97% up the page shows "queue grows" instead.
- **API:** `GET /api/burst`, `POST /api/spec`, `GET /api/ci`, `GET /api/scenarios`, `GET /health`. The burst route also takes a `multiplier` from 0.5 to 30.
- **Code:** `capacity.py` holds the model and plan, `iac.py` the spec and renderers, `ci.py` the pipeline.
- **Tests:** the model, the policy checks, the pipeline plan and the API.
- **Not included:** a real cluster or cloud account. Nothing is applied, and the module and component named in the rendered code are not in this folder.
