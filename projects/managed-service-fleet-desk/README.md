# Managed service fleet desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://managed-service-fleet-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team runs databases and message queues on Kubernetes for product teams. It has to offer
them safely, hold each team to the same rules, and upgrade the clusters without breaking anything.
This desk shows those three jobs on a made-up fleet.

**Live demo: [managed-service-fleet-desk.demo.tanglement.ai](https://managed-service-fleet-desk.demo.tanglement.ai)**

The fleet is invented: three clusters and five team services. Nothing touches a real cluster.

![A service checked against the platform standards, and the audit of all services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-service-fleet-desk/docs/main.webp)

## Try it

1. The service orders-db is selected. Press **Check against platform standards**. It breaks five standards: one replica, no backups, no TLS, a public endpoint and an end of life version.
2. Press **Apply platform defaults and render files**. You see the fixed settings, a custom resource, a pod disruption budget, a network policy and the monthly price.
3. Press **Audit all 5 services**. Conformance reads 74.3%, with 2 of 5 clean. Tick the seven boxes from S1 to S7 and press it again. It reads 100%.
4. Press the button for region-a-prod, 1.29 to 1.30. It is blocked, because orders-db runs one replica. Tick **the standards from step 2 are adopted first** and press it again. You get a plan in three waves of 4 nodes.
5. Untick that box and press the region-c-edge button. It is blocked: two operators do not support the next version and only 3 CPU are spare.

## What it does

The app is one page. A **Guided path** card at the top has three shortcut buttons. Under it are three working cards.

| Card | What it does |
|---|---|
| Offer a component | Checks one of five sample service requests, then applies defaults and renders files and a price |
| Standards across teams | A grid of which service fails which of seven standards, with a conformance score |
| Kubernetes upgrade | A plan in node waves, or the reasons it is blocked |

The page works from the five samples. The check and fix endpoints also accept a request you write yourself.

## Why it is built this way

- **Defaults repair what fails.** Applying them raises replicas, turns on backups and TLS, makes the service private, picks a supported version or moves it to another cluster. The limit: each move is chosen on its own, so two moved services are not checked together for room.
- **One list of seven standards.** The single check, the fix and the audit read the same list. The limit: the upgrade plan has its own rules, and applies the standards only when its box is ticked.
- **The upgrade plan looks at the services on the cluster.** It blocks a skipped minor version on the same major version, a version above an operator's range, a single replica and too little spare CPU to drain one node. It does not check memory.
- **The verdicts are plain Python rules.** There is no model in the app. The limit: the rules and the fleet are a small fixed set written for the demo.

![A blocked upgrade with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-service-fleet-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  F[Fixed fleet and samples] --> A
  A --> S[Seven standards: check and fix]
  S --> R[Rendered files]
  A --> P[Price and best cluster]
  A --> U[Upgrade planner]
  S -.->|when adopted| U
  U --> W[Waves or blockers]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Rules | Python modules |
| Page | One HTML file with its own script |
| Data | A fixed fleet written in code |
| Tests | pytest |

## Run it

Needs Python 3.11 or later, with its venv module.

```bash
./run.sh setup
.venv/bin/pytest -q                         # one capacity test fails today
PYTHON=.venv/bin/python ./run.sh serve      # http://localhost:8042
```

## Technical details

- **Standards:** high availability, backups, encryption in transit, private by default, supported version, operator support for the cluster, and room on the cluster.
- **Replica minimum:** 2 for PostgreSQL and ClickHouse, 3 for Kafka and Valkey. The high availability rule applies to production services.
- **Price:** CPU at 0.031 an hour for 730 hours, memory at 3.2 per GB a month, storage at 0.09 per GB and backups at 0.03 per GB, per replica.
- **Waves:** the cluster's nodes split by its node pool size. The plan is a list of steps. Nothing is executed.
- **Endpoints:** `GET /health` and `/api/catalog`, `POST /api/check`, `/api/fix`, `/api/audit` and `/api/upgrade`.
- **Limits:** the server keeps no state and has no sign-in. A request with an unknown component, plan or cluster, or with replicas outside 1 to 9, is refused. A target version that is not a number fails with a server error.
- **Tests:** one capacity test and one style check fail on the current code, so the test command in the run script stops early.
