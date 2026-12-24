# Brain Stimulation Session Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brain-stim-session-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![three.js](https://img.shields.io/badge/three.js-black?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Clinics that treat depression with magnetic brain stimulation need the coil to stay over one spot
on the head for the whole session. This app gives the operator a live 3D view, pauses delivery when
the coil drifts, and gets the session into the patient's chart even when the internet is down.

**Live demo: [brain-stim-session-console-demo.tanglement.dev](https://brain-stim-session-console-demo.tanglement.dev)**

The stimulator is simulated and the patients are invented. This is not a medical device.

![A session paused because the coil drifted off target, with the 3D head and the move guidance](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brain-stim-session-console/docs/session.webp)

## Try it

1. On **Treatment**, type `10` in **PHQ-9 today** and press **Start session**. Pulses count up. At pulse 240 the simulated patient moves and the screen shows **PAUSED**.
2. Press **Back** three times, **Up** twice and **Level coil** twice. The dot returns to the green circle and **Resume** turns on. Press it and the session finishes at 600 pulses.
3. Open **Cloud sync**. Press **Send again**: the audit trail says it was not counted twice. Press **Send tampered copy**: the record is rejected.
4. Press **Turn internet off**, go to **Treatment**, press **New session**, **Start session**, then **Stop**. On **Cloud sync** the record shows **waiting**. Press **Turn internet on** and it uploads.
5. Open **Patients**. The new sessions are in P-1042's history and today's score is on the chart. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Treatment | Start, pause, resume and stop a session, see the coil on a 3D head and a target view, follow the move guidance |
| Patients | Sessions done, PHQ-9 first and latest, response and remission, a chart and the session history |
| Cloud sync | Records sealed on the device, the upload state, resend and tamper tests, the audit trail |

## Why it is built this way

- **The pause is decided by the server, not the screen.** `device.py` checks the coil on each tick and movement, and pauses past 5 mm or 10 degrees. The limit: here the device is a simulation that ticks five times a second, so real hardware would need the check in firmware.
- **Resuming needs a tighter fit than pausing.** Start and resume ask for 3 mm and 5 degrees, so a coil sitting at the edge does not flicker between paused and running. The margins are demo values, not clinical ones.
- **A record is encrypted before it waits.** It is sealed with AES-256-GCM, bound to its workspace and record id, so a changed or moved copy fails to open. The limit: one key per server start stands in for a device key in a key manager.
- **A retry does not add a session.** The record id is the database key, and a second upload is logged as a duplicate.
- **A lost link does not lose the session.** If the browser connection drops mid session, the server stops delivery and records what was given. A server restart at that moment would lose it.

![The sync screen with a duplicate and a tampered record in the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brain-stim-session-console/docs/sync.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen with three.js] <-->|WebSocket: commands and position| D[Simulated stimulator]
  D -->|sealed record| O[(Device outbox)]
  O -->|upload when online| I[Cloud ingest: open, check, store once]
  I --> P[(PostgreSQL patient chart)]
  B -->|HTTP API| P
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, three.js, Vite |
| Server | Python, FastAPI, WebSocket |
| Data | PostgreSQL |
| Encryption | AES-256-GCM from the `cryptography` library |
| Tests | pytest against a real PostgreSQL, Vitest for the screen logic |

## Run it

Needs Python 3.11 or newer, Node 22 and Docker.

```bash
docker build -t stim-console .
docker run --rm -p 8080:8080 stim-console   # then open http://localhost:8080
```

For tests, point `DATABASE_URL` at an empty PostgreSQL, then `pip install -e ".[dev]" && pytest` and `cd web && npm ci && npm test`.

## Technical details

- **Protocol shown:** intermittent theta burst, 600 pulses, run about six times faster than real time.
- **Scores:** PHQ-9 runs 0 to 27. Remission is below 5, response is a drop of half or more.
- **Privacy:** each browser gets its own copy of the sample patients, keyed by a random id. API answers are marked `no-store`. There is no login.
- **Limits:** 100 workspaces (the least recently used is removed), 30 records per device queue, 40 live sessions at once. Idle links close after 10 minutes.
- **Data:** the database lives inside the container and resets when it restarts.
- **Not included:** real hardware, camera tracking of head position, a mobile app, user accounts and regulatory controls.
