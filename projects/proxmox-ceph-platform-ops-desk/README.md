# Operations desk for self-run Proxmox and Ceph

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A team that takes over its own servers needs to know what runs where, whether a storage
cluster can lose a machine, and which cost cuts will really lower a bill. This desk shows
those answers for a sample estate of rented servers, a rack and two public clouds.

There is no hosted demo; run it on your own machine. The estate, metrics and invoices are invented.

![The storage table with one cluster that cannot lose a node](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proxmox-ceph-platform-ops-desk/docs/main.webp)

## Try it

1. Read the table under **2. Ceph capacity, node-loss headroom and upgrade gate**. The fsn-prod cluster cannot lose a node, so its rolling upgrade is blocked.
2. Under **4. Incident response**, the open incident shows its timeline, root cause and runbook. Press **Open** to read another.
3. Under **5. Rightsizing candidates (30-day p95)**, tick fsn-dev-replica-1, fsn-dev-replica-2 and aws-ci-runners, then press **Build plan from ticked rows**.
4. Read section 6. The cloud saving shows on the next projected invoice. The dedicated servers show freed capacity and no money.
5. Press **Tick every resize**, build the plan again, then read section 7 to see which earlier changes reached an invoice.

## What it does

| Part | What it does |
|---|---|
| Where the estate runs | Five sites, their size, software and monthly cost |
| Ceph | Fill level, days to nearfull and what happens if one node dies |
| Performance | Commit latency, slow operations and overcommit, with a verdict |
| Incidents | Timeline, root cause and runbook |
| Rightsizing and bills | Smaller targets, and whether each saving reaches an invoice |

## Why it is built this way

- **The upgrade verdict comes from capacity after a node is lost.** A cluster passes if its used space still fits under 85% on the remaining nodes. The limit: it is a total over the cluster and ignores how data sits on single disks.
- **A saving on paper is kept apart from a saving on the bill.** Flat-billed servers show freed cores and memory. The limit: the projection does not model commitment discounts, which can absorb a cloud saving.
- **Earlier changes are checked against invoices.** A change counts as verified when the invoice fell by at least 90% of the expected saving. The limit: the whole difference is credited to the change.
- **Busy machines are left alone.** A workload above 80% CPU or 85% memory at its 95th percentile gets no saving. The limit: it uses one figure for each, not a history.

![A rightsizing plan splitting savings on paper from savings on the bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proxmox-ceph-platform-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> D[Fixed sample estate and metrics]
  D --> C[Capacity and upgrade gate]
  D --> P[Performance verdicts]
  D --> R[Rightsizing and invoice checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Data | Sample values written in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/proxmox-ceph-platform-ops-desk
pip install -e ".[dev]"
pytest
uvicorn pcephops.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No AI model.** The answers are arithmetic on the sample data.
- **Targets:** size for 60% CPU at the 95th percentile, and 60% memory for databases or 75% for others.
- **Performance verdicts:** slow operations first, then commit latency above 25 ms or 15 ms, then CPU overcommit above 4.0.
- **Privacy:** the page sends only the names of the ticked rows, and the app has no store for them.
- **Not included:** any connection to real clusters, clouds or billing, and sign-in.
