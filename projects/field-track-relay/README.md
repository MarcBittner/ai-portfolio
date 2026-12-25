# Field Track Relay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-track-relay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![gRPC](https://img.shields.io/badge/gRPC-244c5a)](https://grpc.io/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A forward team has a drone detector, a terrain survey and an identity checkpoint. Each reports
in its own format, and the link back drops. This relay puts all three onto one map and holds
reports until the link can carry them.

**Live demo: [field-track-relay-demo.tanglement.dev](https://field-track-relay-demo.tanglement.dev)**

All data is invented. The link and the receiving map system are simulated.

![The relay page with its map, device adapters and report list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-track-relay/docs/main.webp)

## Try it

1. Press **Receive field reports**. The page reads "6 reports received, 2 rejected". The drone detector has started sending `lat_e7` and `lon_e7`.
2. Under **Adapters**, set the drone detector's **Latitude field** to `lat_e7`, **Longitude field** to `lon_e7` and **Divide by** to 10000000. Press **Save and replay**. Both reports join the queue.
3. Press **Send over link** while **Link** is **Down**: nothing leaves. Choose **Thin** and press it again. Three urgent reports go, and the other three wait.
4. Choose **Up** and press **Send over link**. All six show as delivered. Press **View** on report 5 to see the device's data, the map XML and the gRPC message.
5. Type a need under **What they need**, press **Add note**, then **Download field report**.

## What it does

| Part | What it does |
|---|---|
| Map client picture | Draws a fixed area and marks reports in it as delivered or waiting |
| Adapters | Per device: which fields hold the id and position, and what to divide by |
| Reports | Each report with its status; converted ones also show urgency and size |
| Back to the product team | Takes notes and builds a field report with delivery counts and waits |

## Why it is built this way

- **An accepted report is saved before it is sent.** It is written to SQLite, so it outlasts an app restart while that file stays. Beyond 500 browser sessions, the least recently changed ones are deleted.
- **A renamed position field is fixed on the page.** Saving the adapter replays the rejected reports, with no new request to the device. Reports already queued are not converted again. Fields such as hazard or result are read by fixed names.
- **A position outside the valid range is rejected.** A wrong divide-by value that stays in range is accepted, and the position is wrong.
- **A thin link has a byte budget, and urgent reports spend it first.** Each send carries up to 1200 bytes. Sending stops at the first report that does not fit, so one oversized report holds back those behind it.

![The report list after a send over a thin link](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-track-relay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Device reports] --> A[FastAPI app]
  B[Browser page] --> A
  A --> C[Adapter and range check]
  C --> Q[(SQLite queue)]
  Q -->|send over simulated link| G[gRPC receiver in the same process]
  C --> X[Cursor on Target XML]
  A --> R[Field report]
```

## Stack

| Layer | Choice |
|---|---|
| Server | FastAPI, Pydantic, Uvicorn |
| Storage | SQLite |
| Output | gRPC, Cursor on Target 2.0 XML |
| Page | HTML, CSS and JavaScript |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The container uses 3.12.

```bash
cd projects/field-track-relay
pip install -e ".[dev]"
pytest -q
uvicorn relay.api:app --port 8080
```

`RELAY_DB` sets where the database file goes.

## Technical details

- **Device input:** `POST /api/v1/reports` takes a source (`uas`, `survey` or `idcheck`) and up to 12 fields, names up to 40 characters and values up to 200. The endpoint answers duplicate for an identical report already in that exercise from the same source.
- **Limits:** 200 reports and 20 notes per exercise. The page has two batches of sample reports.
- **Sessions:** the page makes a random id and keeps it in the browser. There is no sign-in, so whoever sends the same id sees the same exercise.
- **Output:** the XML is built and shown but not sent to a map server. The gRPC receiver accepts what it is sent, over an unencrypted local connection.
- **Field report:** Markdown with delivered, queued and rejected counts and waiting time in exercise minutes per source, adapter settings that differ from the defaults, and notes.
- **Not included:** a real radio link and automatic sending on a timer.
