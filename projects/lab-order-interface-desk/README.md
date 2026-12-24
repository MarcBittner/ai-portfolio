# Lab order interface desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-order-interface-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A diagnostic lab receives test orders from hospitals and sends the results back. When a message
gets stuck, a patient waits. This desk shows each stuck message with its cause and owner, says
whether the next hospital can go live, and writes the weekly status from the same facts.

**Live demo: [lab-order-interface-desk-demo.tanglement.dev](https://lab-order-interface-desk-demo.tanglement.dev)**

The hospitals, patients and messages are invented.

![Stuck orders and results, with the reason and owner of each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-order-interface-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top shows six messages on hold, the next hospital as not ready, and two overdue items.
2. Press **M1003**. Its test code is unknown to the lab. Choose **MRD-BLOOD (blood)** and press **Add mapping and replay**. M1003 and M1007 are both delivered.
3. Press **M1005**, then **Send back to the site**, then **Receive corrected message**. The order now names its provider and is delivered.
4. Press **Go-live readiness**. Lakeshore Health has one failing line. Press **Sign off** next to **Support handoff accepted** and it turns to GO.
5. Press **Risks and status**, then **Write status update**. The text lists what is held, what blocks the next go-live and what is late.

## Screens

| Screen | What it does |
|---|---|
| Orders and results | Eight messages with state, problem and owner, and the raw message with the faulty field marked |
| Go-live readiness | Five pass or fail checks for each hospital |
| Risks and status | Open risks and actions, the change log, and the weekly status text |

## Why it is built this way

- **Readiness is worked out from the records.** Test codes, held messages, overdue items and sign-offs decide it, and there is no field to type a status into. Sign-offs and closed items are clicks, though: closing an overdue risk by hand makes that check pass.
- **Each cause accepts one kind of fix.** The server refuses the others. A missing provider goes back to the hospital, and the lab does not fill it in. The desk names the first fault it finds, so an order with two faults shows the second one later.
- **One mapping releases the orders it was blocking.** The change is written to the log and the held orders are checked again. The desk does not compare the choice with the specimen: mapping a blood test to bone marrow is accepted.
- **The weekly status comes from the same records as the screens.** Code writes each line. It is a snapshot, and the page clears it when something changes.

![Go-live checks for each hospital](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-order-interface-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Sample messages] --> H[HL7 parser]
  H --> C[Checks and hold reasons]
  C --> D[Desk state in memory]
  B[Web page] -->|fix, sign off, close| A[FastAPI app]
  A --> D
  D --> R[Readiness and weekly status]
  R --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Messages | A small HL7 parser in `src/orderdesk/hl7.py` |
| Page | HTML, CSS and plain JavaScript |
| Data | Python objects in memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/lab-order-interface-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn orderdesk.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Messages:** `ORM^O01` orders and `ORU^R01` results, marked as HL7 version 2.5.1. The parser covers what these samples need, not the full standard.
- **Hold reasons:** an unknown test code, no ordering provider, no specimen source, a duplicate order, and a result without the hospital's order number.
- **Results:** a result with no hospital order number is linked again through the lab's own order number.
- **Corrections:** the corrected message is prepared sample data. No hospital is contacted.
- **Privacy:** there is no sign-in. Visitors share one state, and it resets on restart.
- **Tests:** field numbering, the hold reasons, the mapping, linking a result, corrections, readiness and refused fixes.
- **Not included:** a link to a hospital record system or an interface engine, message transport over a network, and saved data.
