# Integration Fleet Fix Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://integration-fleet-fix-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A benefits data platform reads thousands of enrollment files a night. When one carrier changes its
file, a hundred clients can stop at once. This app is for the engineer on call. It groups the stopped
clients by reason, finds the layer of settings where the fewest changes fix them, and shows which
clients an edit would harm before it is released.

**Live demo: [integration-fleet-fix-desk-demo.tanglement.dev](https://integration-fleet-fix-desk-demo.tanglement.dev)**

All clients, carriers, people and files are invented.

![Last night's stopped integrations grouped into five reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-fleet-fix-desk/docs/screenshot.png)

## Try it

1. Press **Start with the largest reason**. The carrier Harborline Dental switched to day-first dates. Some files could not be read. A check held others, read with wrong dates. A table shows which format agrees with the dates on file.
2. The same edit is compared at each layer of configuration. Press **Prove it on every client that inherits it**. The edit is blocked: 7 clients still send the old format, and 4 old overrides hide the fix. It also finds 3 clients whose wrong dates had loaded without an error.
3. Press **Write the exceptions**. The 7 clients are pinned to the old format, the 4 overrides are removed, and the proof passes.
4. Press **Release and load the files**. The first screen shows that 106 files were loaded and how many rows changed.
5. Press **Load the same files again**. Each file is recognised and 0 rows change.

## Screens

| Screen | What it does |
|---|---|
| Last night | Stopped integrations by reason, releases so far, and the share stopped for each source |
| Find the fix | Sample lines, the evidence for an edit, the layers compared, the proof and the release |
| Test a file | Runs your own pasted file and settings through the same reading code |

## Why it is built this way

- **Configuration has four layers, and the advice counts the cost of each.** Platform, export system, source and client settings are merged in that order. The app runs the edit at each layer and adds up edits, pins and removed overrides. It does not estimate time.
- **A file that reads without an error can still be wrong.** Cover mostly starts on the first of a month, so swapped day and month still make a valid date. Each file is compared with the last accepted rows. Up to 20% moved start dates pass this check, which is how 3 files loaded wrong. The proof finds them, because the edit brings them closer to the rows on file.
- **An edit is released only after a run on last night's files.** It is blocked when a client that loaded would stop or drift from its rows on file, when it loosens a safety check, or when over 20% of the known rows it loads would get another value in one field. A smaller share is shown, not blocked. Where dates read the same in both formats, the proof says it cannot tell and names those clients.
- **Loading twice is safe.** A file loaded with the same settings is skipped. A row from a newer file is kept when an older file arrives late. This is SQL with tests, for one table.
- **Some reasons get no suggestion.** What a new coverage code means is a benefits decision, so a person picks it. A file cut short gets a message to the sender, not an edit.

![The proof blocks an edit that would harm clients on the old format](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-fleet-fix-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the visitor's steps] --> A[FastAPI]
  A --> D[Desk: reasons, layers, proof]
  C[Layered YAML settings] --> D
  D --> E[Engine: reads files, runs checks]
  D --> L[(SQLite in memory: coverage rows)]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic for the settings schema, PyYAML |
| Data | SQLite in memory, for loading files into the coverage table |
| Front end | JavaScript and CSS without a build step |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/integration-fleet-fix-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn fleetfix.main:app --port 8080
```

## Technical details

- **Privacy:** your steps are saved in your browser and sent with each request. The server works out the night from them, so they survive a restart and visitors do not see each other. It writes no steps or files to disk. Up to 64 recent results stay in its memory.
- **Data:** a fixed seed makes 2,400 integrations from 16 sources, with 8 to 14 people per client. Real files are far larger. The nightly run is one process: reading and checking the 2,518 files took 0.4 seconds in the container with half a CPU, measured on 24 December 2026.
- **Limits:** 20 steps per visit, 60,000 characters per pasted file, 4,000 per edit.
- **Tests:** small cases worked out by hand for reading, checks and loading. The whole path is tested against the true dates.
- **Not included:** a scheduler, file transfer, sign-in, approval by a second person, undoing one release (only a full reset), and a stored history of configuration. A message to a sender is shown, not sent.
