# Find the message that broke a device inventory

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ot-inventory-defect-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A plant or utility relies on a list of the devices on its control network. When the list is wrong, a support engineer has to show why, often without passing on what the customer's network looks like. This app replays captured messages, finds where the list goes wrong, tries a fix and writes a bug report with identifiers swapped out.

**Live demo: [ot-inventory-defect-replay-demo.tanglement.dev](https://ot-inventory-defect-replay-demo.tanglement.dev)**

All sites, devices and tickets are invented.

![A reproduced defect with the first wrong delivery highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ot-inventory-defect-replay/docs/main.webp)

## Try it

1. With ticket FED-1041 selected, press **Reproduce on current build**. Delivery 7 is highlighted: a controller with a new IP address was recorded a second time. The failed check and its rows appear below the log.
2. Under **Try a fix**, tick **Identify a device by site and MAC address, not by IP address** and press **Replay with fix**. The banner reads "All checks pass on this capture".
3. Press **Validate against all captures**. FED-1057 and FED-1062 still fail. Tick the other two boxes and validate again to see four passes.
4. Press **Build bug report**. The line above the report says 0 of 18 customer identifiers appear in it.
5. Untick **Remove customer identifiers** to see the same report with a site name and addresses in place.

## What it does

| Part | What it does |
|---|---|
| Pick a ticket | Three invented defects with the customer's report and the expected behaviour |
| What happened | Each delivery and its log line, the checks and the inventory afterwards |
| Try a fix | Turns on candidate fixes and replays the ticket or the whole set |
| Report for R&D | Builds a Markdown report with or without identifiers |

## Why it is built this way

- **The program under test runs on its own.** A small Go consumer reads a capture and records its state after each delivery, with fixes switched on in its input. The limit: it is a model with no message broker, and the repeated delivery is written into the capture.
- **Each check is a SQL query.** It is run against the state recorded at each delivery, and the report names where a failing check first returned a row. The limit: a fault that heals before the last delivery is not reported.
- **A fix can be tried on the whole set.** The set includes a capture with no reported defect. The limit: captures are judged by the three checks, not compared with the old build's output.
- **Identifiers become stable stand-ins.** An address turns into a label such as IP-3, so two devices can still be told apart. The limit: only values found in this ticket's messages are swapped. Firmware versions stay.

![The bug report with identifiers replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ot-inventory-defect-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A -->|stdin and stdout| C[Go consumer]
  A --> Q[(SQLite in memory: checks)]
  A --> R[report: swap identifiers]
```

## Stack

| Layer | Choice |
|---|---|
| Consumer under test | Go 1.22 |
| App | Python 3.11 or newer with FastAPI |
| Page | React and TypeScript, built with Vite |
| Checks | SQL in SQLite |
| Tests | Go tests, pytest and Vitest |

## Run it

Needs Go 1.22, Python 3.11 and Node 20 or 22.

```bash
go build -o consumer .
cd web
npm ci
npm run build
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
go test ./... && pytest
uvicorn otreplay.app:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **API:** `GET /api/tickets`, `POST /api/replay`, `POST /api/validate`, `POST /api/report` and `GET /health`. FastAPI adds its own pages at `/docs`.
- **Captures:** messages carry a partition and offset, and one capture holds a consumer rebalance, in the style of a Kafka log.
- **Fixes:** identify devices by site and MAC address, skip an event already processed, and keep the newest firmware reading.
- **Not included:** sign-in, live capture, a real broker and a general purpose scrubber for other data.
