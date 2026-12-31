# Dedicated cluster desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dedicated-cluster-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A provider rents out bare-metal GPU machines as a separate cluster for each customer. Machines must never be
shared by accident, must be wiped between customers, and must keep serving through controller crashes, hardware
faults and upgrades. This desk shows the control loop that does it.

**Live demo: [dedicated-cluster-desk.demo.tanglement.ai](https://dedicated-cluster-desk.demo.tanglement.ai)**

The fleet, tenants and versions are made up. The control plane is an in-memory model of Kubernetes objects, a
leader lease and a provisioner; it connects to no cluster.

## Try it

The guided tour at the bottom of the page does each step for you: ask for a cluster, watch it become ready,
stall the leader so that it writes late, turn the write checks off and see the damage, fail a node, roll out a
bad version, delete a cluster.

## How it works

| Idea | In `src/clusterdesk/engine.py` |
| --- | --- |
| Admission | `admit` refuses a bad `Cluster` and names each wrong field |
| Level-triggered reconcile | `_reconcile` reads what exists and does the next thing, so a restart loses nothing |
| Leader election and fencing | `_elect` hands over an expired lease with a higher token; `claim` refuses older tokens |
| Optimistic concurrency | `claim` refuses a write made from an old `resourceVersion` |
| Node lifecycle | free, reserved, imaging, joining, ready, draining, wiping; faults go to quarantine |
| Finalizer | a deleted cluster stays until every node is drained and wiped |
| Staged rollout | smallest cluster first, health gate, automatic rollback |
| Stable API | the provisioner backend changes without any change to `Cluster` |

Invariants are checked on every response and shown on the page.

Limits: one process holds the state, a visitor's fleet is gone after a restart, and each node takes one step per tick.

## Run

```sh
pip install -e '.[dev]'
pytest
uvicorn clusterdesk.api:app --port 8080
python tests/walk.py http://127.0.0.1:8080/ /tmp   # needs playwright
```
