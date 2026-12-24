# Yard Pre-Marshal Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://yard-premarshal-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

At a container terminal, a truck waits while boxes stacked on top of its box are lifted
off. This app shows the night shift planner which boxes to move before the gate opens,
where to put them and what that changes in lifts at the gate.

**Live demo: [yard-premarshal-desk.demo.tanglement.ai](https://yard-premarshal-desk.demo.tanglement.ai)**

All containers, truckers and times are invented.

![Tonight's moves beside a top view of the yard block](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/yard-premarshal-desk/docs/main.webp)

## Try it

1. Press **Reset shift**. The top row shows 15 truck pickups and 24 rehandles at the gate if nothing moves.
2. On the first job press **Show in yard**. The stack to dig out is outlined in red and the stacks that receive boxes in dashed green.
3. Press **Accept moves** on the first job, and the rehandles left fall from 24 to 20. On the next job choose **No crane free tonight** and press **Skip**.
4. Open **Terminal data** and press **Load rows**. The box holds one good row and one bad row. The good one moves a truck to 06:10; the bad one appears under **Held back from the plan** with its reason.
5. Open **Did it pay off** for the jobs accepted and skipped and the truck-minutes saved. Change **Minutes a truck waits per rehandle** to use your own figure, from 1 to 30.

The demo is shared, so another visitor's clicks can change the numbers.

## Screens

| Screen | What it does |
|---|---|
| Tonight's moves | Jobs in pickup order, with the moves or a note to plan by hand, beside a top view of the block |
| Terminal data | Loads appointment rows and lists the rows held back, with the SQL that cleans them |
| Did it pay off | Planner decisions and the truck-minutes the accepted moves are estimated to save or cost |

## Why it is built this way

- **A planned move does not bury an earlier pickup.** A box goes only onto a stack where each box with a pickup leaves no sooner than it does, and a box with no pickup goes only onto stacks with none. The limit: it knows only the appointments loaded, and it does not check their dates.
- **Known kinds of bad row are held back with a reason.** A wrong ISO 6346 check digit, an unknown pickup time format, a box not in the yard and a replaced rebooking are listed. The limit: the date itself is checked poorly: 30 February fails the whole load with a server error, and day 00 is accepted as another date.
- **The saving is replayed, not added up.** The loaded pickups are run in time order on the yard as loaded and again after the accepted moves. The limit: it is a model of the lifts, not a measurement, and the result can be worse than before.
- **The planner decides.** A job is moved in the records only when accepted, and a skip records one of four reasons. The first reason is already selected.

![Rows held back from the plan, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/yard-premarshal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  E[Invented terminal extract] --> L[SQL cleaning]
  A --> L
  L --> D[(PostgreSQL)]
  A --> R[Yard rules]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Uvicorn, psycopg |
| Data | PostgreSQL, with cleaning written in SQL |
| Screen | HTML, CSS and JavaScript |
| Planner | Rules that pick the nearest safe stack |
| Tests | pytest for the yard rules, the data cleaning and the API |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database. Starting the app drops and rebuilds its own tables there. It listens on port 8080.

```bash
export DATABASE_URL=postgresql://postgres@localhost/postgres
pip install -e ".[dev]"
pytest
python -m yarddesk
```

## Technical details

- **Data:** raw rows land as text. SQL normalises and checks them, and a later rebooking replaces the earlier one. The sample extract is built from a fixed seed.
- **Planner:** greedy, one job at a time, on an 8 by 4 block with stacks up to 4 high. It does not search for the best set of moves.
- **Extra rows:** one load takes up to 20 rows and 2,000 characters of container, pickup time and trucker, and the demo keeps up to 200 raw appointment rows.
- **Sharing:** the data resets when the app starts, and visitors share it. There is no sign-in.
- **Not included:** a live terminal system, crane travel planning and more than one yard block.
