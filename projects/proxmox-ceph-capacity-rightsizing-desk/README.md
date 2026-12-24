# Server capacity and savings desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://proxmox-ceph-capacity-rightsizing-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone who runs their own servers needs to know if a storage cluster can lose a machine, and which
cost savings will really show on a bill. This screen works both out for a sample estate.

**Live demo: [proxmox-ceph-capacity-rightsizing-desk-demo.tanglement.ai](https://proxmox-ceph-capacity-rightsizing-desk-demo.tanglement.ai)**

The servers, usage figures, prices and invoices are invented.

![Three storage clusters, one unable to lose a node](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proxmox-ceph-capacity-rightsizing-desk/docs/main.webp)

## Try it

1. Read the first table. The `fsn-prod` cluster is 74.9% full today but would reach 89.9% if one node died, so its upgrade reads "Blocked".
2. In the second table tick `fsn-dev-replica-1`, `fsn-dev-replica-2` and `aws-ci-runners`, then press **Build plan from ticked rows**.
3. Read the third table. The plan saves 856 dollars a month on paper, and 560 reaches the next invoice. The Hetzner servers bill a flat fee, so their share is only spare capacity.
4. Press **Tick every resize** and build again to see each invoice.
5. Read the last table: earlier changes with the invoice amount before and after, including one that a commitment contract swallowed.

## What it does

| Part | What it does |
|---|---|
| Ceph capacity and node-loss headroom | Fill level, days of room, what happens without one node and an upgrade verdict |
| Rightsizing candidates | Suggests smaller virtual machines from usage at the 95th percentile |
| What the bills will show | Splits a ticked plan by invoice |
| Past changes checked against the invoices | Labels each listed change verified, partly or not on the bill, from recorded amounts |

## Why it is built this way

- **Fill level is judged with a node gone.** A cluster passes only if the data still fits within about 85% of the raw space left after losing one node. It uses cluster totals, so a single fuller disk can cross the line earlier.
- **Busy workloads show no saving.** Above 80% CPU or 85% memory the saving is zero and the page shows no target size. Memory is sized for 60% use on databases and 75% on others, and is never raised.
- **A flat-fee server saves nothing until it is cancelled.** The plan puts zero on those invoices and shows how much of a node has been freed. It projects cloud savings in full and does not know about commitment contracts.
- **Past savings are judged from invoice amounts.** A change counts as verified when the recorded drop is at least 90% of the expected amount. The before and after amounts are typed into the sample data, not read from the monthly invoice list, and a drop cannot be traced to one change.

![A resize plan split into paper savings and billed savings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proxmox-ceph-capacity-rightsizing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[Cluster check]
  A --> R[Rightsizing and plan]
  A --> P[Bill check]
  C --> D[Sample data in code]
  R --> D
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | Values written in one Python file, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/proxmox-ceph-capacity-rightsizing-desk
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8062
```

## Technical details

- **Disk advice can be too low.** The blocked cluster is told to add about 3 disks. Adding one to each of three existing nodes still leaves it over the line, because each of those nodes becomes a bigger loss. Treat the count as a floor.
- **Days of room** come from a fixed daily growth figure for each cluster.
- **Disk spread** shown per cluster is generated around the average, not measured.
- **Sizing:** processor count aims to put the 95th percentile near 60%, in steps of two, usually at least 2 and never above today's size, so a quiet machine can land well below. Memory is sized in steps of four gigabytes, capped at today's size.
- **Prices** are fixed monthly rates per processor and gigabyte for each platform.
- **Nothing is connected:** no Proxmox, Ceph or cloud account is read, and no model is used.
- **Interface:** `GET /api/ceph`, `GET /api/rightsizing`, `POST /api/rightsizing/plan`, `GET /api/bills`, `GET /health` and the page at `GET /`. A plan of up to 100 ids returns 404 if one is unknown.
