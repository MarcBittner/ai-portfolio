# Brain stimulation session console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brain-stim-session-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

Some clinics treat depression with magnetic brain stimulation, and the coil has to stay over one
spot on the head. This app shows the operator where the coil is, pauses delivery when it drifts,
and gets the session into the patient's record, also after the internet has been down.

**Live demo: [brain-stim-session-console-demo.tanglement.dev](https://brain-stim-session-console-demo.tanglement.dev)**

The stimulator is simulated and the patients are invented. This is not a medical device.

![A session paused because the coil drifted off target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brain-stim-session-console/docs/main.webp)

## Try it

1. On **Treatment**, type a score such as 10 in **PHQ-9 today** and press **Start session**. At pulse 240 the simulated patient moves and the screen shows **PAUSED**.
2. Press **Back** three times, **Up** twice and **Level coil** twice. **Resume** turns on. Press it and the session finishes at 600 pulses.
3. Open **Cloud sync**. Press **Send again**: the audit trail says it was not counted twice. Press **Send tampered copy**: the copy is rejected.
4. Press "Turn internet off", go to **Treatment**, press **New session**, then **Start session**, wait a few seconds and press **Stop**. On **Cloud sync** the record is waiting. Press "Turn internet on" and it uploads.
5. Open **Patients**. Patient P-1042 now has 16 sessions, with your score on the chart. **Reset sample data** starts the sample over; stop a running or paused session first.

## What it does

| Tab | What it does |
|---|---|
| Treatment | Start, pause, resume and stop a session, watch the coil on a 3D head and a target view, follow the move guidance |
| Patients | Sessions done, first and latest PHQ-9 score, status, a chart and the session history |
| Cloud sync | Sealed records waiting or uploaded, an internet switch, resend and tamper tests, an audit trail |

PHQ-9 is a depression score from 0 to 27.

## Why it is built this way

- **The server decides the pause.** The device code checks the coil after a command and on each tick while running, and pauses past 5 mm or 10 degrees. The limit: the device is a simulation that ticks about five times a second, so real hardware would need this in firmware.
- **Resuming needs a tighter fit than pausing.** Start and resume ask for 3 mm and 5 degrees, which leaves a gap before the next pause. These are demo margins.
- **A record is sealed before it is stored for upload.** It is encrypted with AES-256-GCM and bound to its workspace and record id, so a changed copy fails to open. The limit: the key lives in the server process, and a restart deletes records still waiting.
- **A resent record does not add a session.** The record id is part of the database key, and **Send again** logs a duplicate while the record is stored. The limit: two records with different ids count as two sessions.
- **A closed browser link stops the session.** When the server sees the link close, it ends delivery and seals a record of the pulses given. The limit: a link that goes silent is noticed late, by the server's keepalive, and a removed workspace keeps no record.

![A duplicate and a tampered record in the sync audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brain-stim-session-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen with three.js] <-->|WebSocket| D[Simulated stimulator]
  D -->|sealed record| O[(Outbox table)]
  O -->|upload| I[Ingest: open and store once]
  I --> P[(Session history)]
  B -->|HTTP API| P
```

The outbox and history share one database, and device and cloud are one server program.

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, three.js, Vite |
| Server | Python, FastAPI, Uvicorn, WebSocket |
| Data | PostgreSQL through psycopg |
| Encryption | AES-256-GCM from the `cryptography` library |
| Tests | pytest against a real PostgreSQL, Vitest for the screen logic |

## Run it

Needs Docker. The image builds the screen and carries its own database.

```bash
cd projects/brain-stim-session-console
docker build -t stim-console .
docker run --rm -p 8080:8080 stim-console
```

Then open http://localhost:8080. To run the tests, set `DATABASE_URL` to an empty UTF-8
PostgreSQL database, with Python 3.11 or later and Node 22:

```bash
cd projects/brain-stim-session-console
pip install -e ".[dev]"
pytest
cd web && npm ci && npm test
```

## Technical details

- **Protocol shown:** intermittent theta burst, 600 pulses, run about six times faster than real time.
- **Scores:** once there are two sessions, a latest score below 5 reads remission; otherwise a drop of half or more reads response. A score outside 0 to 27, or with a fraction, is dropped without a message.
- **Privacy:** each browser gets its own copy of the sample patients under a random id. The app marks its API answers `no-store`, apart from server errors. There is no sign-in.
- **Limits:** about 100 workspaces, then those connected to longest ago are removed, even mid-session; a 41st session opened in turn is refused; a session left untouched for 10 minutes while not running is closed. A device keeps about 30 records and drops the oldest, even if it is still waiting.
- **Data:** with no `DATABASE_URL` set, the Docker image keeps its database inside the container, reset on restart.
- **Not included:** real hardware, head tracking, user accounts or regulatory controls.
