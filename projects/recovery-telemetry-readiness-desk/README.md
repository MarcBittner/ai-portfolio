# Ransomware Restore Readiness Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://recovery-telemetry-readiness-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

After a ransomware attack, a company needs to know which machines it can bring back, in
what order, and what is in the way. This desk gathers records from three kinds of tool,
joins them by machine name, scores each one and lists a restore order.

**Live demo: [recovery-telemetry-readiness-desk.demo.tanglement.ai](https://recovery-telemetry-readiness-desk.demo.tanglement.ai)**

All machines, vendors and figures are invented.

![The readiness table after pulling the records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recovery-telemetry-readiness-desk/docs/main.webp)

## Try it

1. Press **1. Pull telemetry**. The totals read 4 ready, 5 at risk and 1 not recoverable of 10.
2. Read **Ingest log**. A login expired part way and was renewed, and one service said it was being asked too often, so the pull waited and went on from the same page.
3. Read **Recoverability**. Each row gives a score and a status, with reasons where a machine is not ready. One billing server has a stale backup, an old snapshot and a silent security sensor.
4. Read **Restore order**. Machines that depend on others come in later waves. The billing server is marked blocked.
5. Press **2. Pull again after a vendor changes its schema**. The backup service now sends renamed fields. The log says so, and the table stays the same.

## What it does

| Part | What it does |
|---|---|
| Pull | Logs in to three simulated services (backup, hypervisor, endpoint security) and reads them page by page |
| Ingest log | Each login, page, wait and format change |
| Totals | Counts of ready, at risk and not recoverable machines, and the calls and waiting time |
| Recoverability | Site, score, status and reasons per machine |
| Restore order | A wave number per machine from what each one needs first |

## Why it is built this way

- **The awkward parts of a vendor link are in the demo.** The client renews an expired login, waits when told to slow down and keeps its place. The limit: the three services are stand-ins inside the app, and the wait is counted, not slept.
- **A backup format change is absorbed.** The old and new backup formats give the same machine records. The limit: only this one change is known, and a different rename of a record's fields would fail the pull.
- **A status comes with its reasons.** Each problem takes 25 points off 100, and the row lists the problems. The limit: three or more problems mean not recoverable, so one very old backup alone reads "at risk".
- **Order follows dependencies.** A machine gets a later wave than everything it needs. The limit: a blocked machine is marked, but the machines that need it are not.

![The restore order by wave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recovery-telemetry-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> I[Ingest client]
  I --> V[Three simulated vendor services]
  I --> N[One record per machine]
  N --> S[Score and restore order]
  S --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| Data | Written in the source, held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/recovery-telemetry-readiness-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn readiness.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Age limits for a backup:** 12 hours for data and identity machines, 24 for applications, infrastructure and the edge. A snapshot is old after 24 hours.
- **Data:** fixed records against a fixed clock, so each pull gives the same answer.
- **Interface:** `GET /api/readiness` runs a fresh pull. Add `drift=true` for the renamed format.
- **Privacy:** the page takes no input from a visitor beyond the two buttons, and the app stores nothing.
- **Limits:** the machine list comes from the source. A machine with no backup record is left out of the table and totals, yet still appears in the restore order, unmarked.
- **Not included:** real vendor connections, restoring anything, sign-in and history.
