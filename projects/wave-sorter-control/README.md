# Wave and Sorter Control

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wave-sorter-control-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A warehouse shift supervisor has trucks leaving at fixed times and a conveyor that sorts
cartons to packing lanes. This app predicts which groups of orders, called waves, will miss
their truck. It suggests the change that saves the most time and checks a new sorter before it goes live.

**Live demo: [wave-sorter-control-demo.tanglement.dev](https://wave-sorter-control-demo.tanglement.dev)**

The orders, equipment and timings are invented and simulated.

![The shift floor at 06:00 with three waves predicted to miss their truck](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wave-sorter-control/docs/main.webp)

## Try it

1. Press **Restart shift**. The clock reads 06:00 and three waves will miss their cutoff. **Suggested now** offers a change and the late minutes it saves.
2. Set **Release order** to **Earliest cutoff first**. The headline turns to "Every open wave is predicted to make its cutoff".
3. Press **Jam lane D2 (20 min)**. Now five waves will miss. Set **Flex lane D4** to **Air** and they recover.
4. Press **Run to end of shift**. The headline reads "Shift complete: 0 of 5 waves shipped late".
5. Open **Site commissioning** and press **Run checkout**. It passes 5 of 7 checks. Set the Air divert to **D2** and the Freight divert to **D3**, then run it again: 7 of 7.

## Screens

| Screen | What it does |
|---|---|
| Shift floor | Waves with predicted finish times, lanes, suggested changes and an event log |
| Site commissioning | Compares the settings loaded in a sorter with the drawing, and sends a single scan message |

## Why it is built this way

- **Cartons are released only when a lane has room.** Otherwise the belt fills with cartons that go round and delay the urgent wave. If a lane jams after the release, the cartons already on the belt still go round until it clears.
- **A repeated scan message is ignored.** Equipment resends a message when a reply is slow, and one carton should not be diverted twice. A repeat is known by its scanner and sequence number. A resend under a new number is treated as a new carton.
- **Finish times are predicted from simulated shifts, and the error is on the screen.** The model learned from 40 simulated shifts. On 12 it had not seen, it was off by 2.9 minutes on average. Dividing cartons by line speed was off by 10.3. Those shifts all released the earliest cutoff first, and none were real.
- **The checkout tests the routing code the floor uses.** Both build the same `Router`. The checkout runs seven checks. It proves those seven, not the wiring or the machines.

![The site checkout with two failed checks, showing the expected and actual commands](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wave-sorter-control/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] --> A[FastAPI app]
  A --> F[Simulated shift floor]
  F --> O[Order release] -->|carton inducted| E[In-process event log]
  E --> R[Sorter routing] -->|divert| E
  E --> K[Pack lanes] -->|packed| E
  A --> M[Finish-time model] -->|predictions| F
  A --> C[Site checkout] -->|test messages| R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite 6 |
| Prediction | Least squares written in plain Python, trained when the server first needs it |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and Node 22.

```bash
cd projects/wave-sorter-control
cd web && npm ci && npm run typecheck && npm run build && cd ..
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m wavectl   # http://localhost:8080
```

## Technical details

- **Data:** five waves, three carriers and four packing lanes, set in `floor.py`. Time moves one minute per step.
- **Privacy:** there are no accounts. Each browser session gets its own shift, held in memory. The server keeps the latest 100 and loses them on a restart.
- **Suggestions:** the app tries at most four changes, releasing the earliest cutoff first or opening D4 for one of three carriers, and shows the best two. It does not try pairs of changes.
- **Messages:** a simple text format, `SCAN|SC01|1|PKG-AIR-001` in and a divert command out. It is not a real equipment protocol.
- **Tests:** they cover carton counts, release order, recovery from a jam, prediction error and the checkout.
- **Not included:** sign-in, a database, real equipment, an outside message broker and a link to a warehouse management system.
