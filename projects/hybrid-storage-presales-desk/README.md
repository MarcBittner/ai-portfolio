# Hybrid Storage Presales Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hybrid-storage-presales-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A storage sales engineer has to turn a customer's answers into a design, a cost and an honest test
result. This app shows which questions are still open, compares three designs over three years, and
holds back the architecture sign-off until the weak points are accepted.

**Live demo: [hybrid-storage-presales-desk-demo.tanglement.dev](https://hybrid-storage-presales-desk-demo.tanglement.dev)**

All customers are invented. The prices are round planning figures, not quotes.

![The discovery form with three designs and their three-year cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-storage-presales-desk/docs/main.webp)

## Try it

1. Open the page. The first sample loads by itself. Under **3. Design and 3-year cost** the hybrid design is recommended at $1,424,917. The cloud-only design costs more and has a limit: three sites get no single namespace.
2. Under **Pick an opportunity**, press the sample whose name ends in "backup archive". The test table shows that restoring 300 TB over the network takes 190.5 hours, against a target of 48.
3. Press **Request sign-off**. It is not signed off, and the two reasons are listed.
4. Tick both boxes that start with **Customer accepts**, then press **Request sign-off** again. The brief below changes from draft to signed off.
5. Press the sample whose name ends in "analytics". Discovery is 29% complete, ten questions are listed, and no design is offered.

## What it does

| Part | What it does |
|---|---|
| Discovery | A form for capacity, growth, sites, network link and recovery targets. Change a value and press **Qualify and design** |
| Qualification | How complete the answers are, what to ask next and who should be in the room |
| Design and 3-year cost | Cloud-native, hybrid and on-premises options with parts, cost and known limits |
| Proof of concept | Six checks marked pass, condition, open or fail, each with its evidence |
| Architecture sign-off | The decision, what blocks it, and a brief for executives and architects |

## Why it is built this way

- **No design comes out of missing basics.** Without capacity, the share of recently read data and the protocols, the server refuses to calculate. Limit: missing growth counts as zero and a missing site count as one, so those two can make a design look cheaper.
- **The recommendation is the cheapest option without a known limit.** In the backup sample the cloud-only design is cheaper, but it leaves several sites without one namespace, so hybrid is chosen. Limit: the on-premises option carries a limit in the code, so it is shown for comparison only.
- **A failed check blocks sign-off, even when it is accepted.** Set **Link Gbps** to 0.1 in the first sample and tick the boxes: replication still fails and the design stays unsigned. Limit: there is no sign-in, so the page does not prove who accepted the open points.
- **Read speed stays marked as open.** The app has no storage hardware to measure, so it asks for a test on the customer's network. Limit: accepting that open test is enough for sign-off; the app does not ask for the result.

![The proof of concept checks and the sign-off decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-storage-presales-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> Q[Qualification]
  A --> D[Design and cost]
  A --> P[Proof of concept checks]
  Q --> S[Sign-off and brief]
  D --> S
  P --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Cost and sizing | `design.py`, with a price table |
| Checks | `poc.py`, on a small file store in memory |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. The app opens on port 8080.

```bash
cd projects/hybrid-storage-presales-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn desk.api:app --port 8080
```

## Technical details

- **What the checks really test:** three of them run on 200 small files in memory: one copy by two paths, recovery from a snapshot, and tiering by age. They test the idea, not a storage product.
- **Network times:** calculated from the discovery answers at 70% of the link speed.
- **Prices:** flat amounts per TB and month in `design.py`. Network fees and discounts are not included.
- **No model:** questions, designs and briefs come from rules and templates.
- **Privacy:** the server keeps no answers. The form values are sent with each request and are gone when the page is reloaded.
- **Tests:** incomplete discovery, sign-off, a failed check, transfer time, the recommendation, the snapshot and bad input.
- **Not included:** sign-in, saved opportunities, real storage systems and a connection to cloud partner portals.
