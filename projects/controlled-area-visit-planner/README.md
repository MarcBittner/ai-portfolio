# Controlled area visit planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://controlled-area-visit-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A plant is still being built, and export-controlled hardware is already coming in. So are electricians,
customers and colleagues from abroad. This planner walks each visitor's way through the floor plan, hour by
hour. It tells the head of security who would see what, which door is not ready, and the cheapest step that
fixes it.

**Live demo: [controlled-area-visit-planner-demo.tanglement.dev](https://controlled-area-visit-planner-demo.tanglement.dev)**

The plant, the people, the licences and the hardware are invented.

![The floor plan with a visitor's way in red and the line of sight to the hardware](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controlled-area-visit-planner/docs/screenshot.png)

## Try it

1. Read the dark box: 2 of 5 visits can go ahead. The map shows Thursday at 10:00. Four colleagues walk past glass W1 with the payload bench behind it. Three are covered by the licence. Jonas once held another citizenship, and for ITAR that counts.
2. Under **Tested, and not enough** the other way in fails, because door D16 is shut. Press **Door D16 is ready on Wednesday**. Now the top line under **What would clear it, cheapest first** costs nothing. Press its **Take this step**: the way moves to the meeting room and turns green.
3. Press **The reader at D4 fails its test**, then **Payload bench** in the list. The hall would stand open for two days. Compare the steps: another room, a guard for 48 hours, or a crew that waits for 80.
4. Take one, then press **Write the week's orders**. You get the week for guards and escorts. What is not cleared is written as a stop.

## What it does

| Part | What it does |
|---|---|
| Floor plan | Rooms, doors, glass and hardware at one hour, with the way in and the line of sight |
| The week | Visits and hardware deliveries, each with an answer |
| What would clear it, cheapest first | Steps that were tried on the whole week, with their cost in hours |
| Who is cleared for what is out at that time | Person by person, with the licence or the reason |
| Orders for guards and escorts | The week as a text to copy or download |
| Change the plan | New visits, people, door dates, licences, or a plan file of your own building |

## Why it is built this way

- **It checks the way, not only the room.** A finding can come from glass beside a corridor, or from a door frame without a reader. The limit: it takes the way with the fewest doors, and counts the rooms on it for the whole visit.
- **Citizenship is read as the two laws read it.** For ITAR each country ever held counts, for the EAR the latest one. A country under a policy of denial stays blocked, whatever the licence says. The limit: it applies the licences you enter and knows no exceptions. Export counsel decides.
- **An unchecked person counts as not cleared.** Two electricians without a checked status may not stand near controlled hardware alone. The limit: the tick for "status checked" is a person's word.
- **A step must not break something else.** The planner changes a copy of the week and checks it again. If one step is not enough, it tries two together. The limit: it does not search for three.
- **Hardware needs a closed room.** Doors to a lower zone must be locked, shut or guarded for the whole stay, nights too. The limit: walls, ceilings and alarms are not checked.

![The hall with an open door frame, and three ways to close it with their cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controlled-area-visit-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Plan file or forms] --> I[io.ts: reads the plan, writes the orders]
  I --> E[engine.ts: ways, sight, licences, steps]
  E --> P[React page with the floor plan]
  S[FastAPI] -->|built files| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/controlled-area-visit-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn visitplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** names and citizenships stay in your browser's local storage. The server only sends the page. "Reset sample data" removes them.
- **Costs:** a blind takes a quarter of an hour, a rebooked visit one hour. Covered hardware stops its crew. These are house rules in `engine.ts`.
- **Escorts:** a checked U.S. person, one visit at a time, five visitors at most.
- **Limits:** one week in whole hours, 40 rooms, 60 doors, 20 visits and 20 pieces of hardware.
- **Tests:** the rules run on a small building worked out by hand, and one test clears the whole sample week step by step.
- **Not included:** a link to a badge or visitor system, sign-in, network access to technical data, and legal advice.
