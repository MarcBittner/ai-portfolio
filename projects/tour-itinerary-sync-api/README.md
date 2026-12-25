# One tour schedule that every app can keep up with

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tour-itinerary-sync-api-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A touring crew reads the same schedule on phones and laptops while flights move under them.
This service keeps one record of shows, people and flights, tells each app what changed and
checks the bookings against a flight feed.

**Live demo: [tour-itinerary-sync-api-demo.tanglement.ai](https://tour-itinerary-sync-api-demo.tanglement.ai)**

The tour, crew, bookings and flight feed are invented.

![The five steps with the results of loading and syncing the tour](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tour-itinerary-sync-api/docs/main.webp)

## Try it

1. Press **Reset demo data**, then **Load tour**. You see three shows, three crew members and seven flight legs.
2. Press **Sync iOS**, then **Sync web**. Each pulls the whole tour. Press **Sync iOS** again and it pulls nothing new.
3. Press **Edit from iOS, then web**. The first edit saves and the second is refused with a 409 and the current row.
4. Press **Reconcile**, then **Poll feed**. You see the mismatches, then a delay and a cancellation applied.
5. Press **Poll again**, then **Sync iOS**. The events count as duplicates and the sync brings the changed legs.

## What it does

| Part | What it does |
|---|---|
| Data model | Shows the tour, its shows, the crew and the number of legs |
| Two apps sync | Each app keeps its own place in one change feed |
| Conflicting edits | Sends two edits made from the same revision |
| Reconcile | Compares the bookings with the provider's list |
| Flight feed | Applies delay and cancel events to the legs |

The demo data is shared, so other visitors' presses change what you see.

## Why it is built this way

- **A stale edit is refused.** An edit carries the revision it was made from. If the row has moved on, an edit of listed fields with text values gets a 409 with the current row. It checks the revision, not whether the two edits touch the same field.
- **Apps pull from a cursor.** Changes go into a numbered feed. A sync reads the entries after the app's number into a copy the server keeps for that app. Each entry carries the row as it is now, not as it was then.
- **A repeated feed event is skipped.** Events are stored by id. The check is by id alone, so a corrected event with a used id is skipped too.
- **Reconciling reports and does not fix.** It flags legs whose status is `cancelled`, passenger counts and departure times that differ from the provider's list, flights only one side has, and people with no live flight into a show's airport. A departure time passes if any traveller's matches, and a flight the provider does not know gets no other check. Airport ORD is skipped in the last check.

![The second edit refused and the reconcile findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tour-itinerary-sync-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI]
  F[Stand-in flight feed] --> A
  A --> D[(SQLite in memory)]
  D --> C[Change feed]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite in memory |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No key or account is needed.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn tour_sync.app:app --port 8080
```

## Technical details

- **Edits:** `PATCH /api/{person|leg|show}/{id}` takes a revision and fields. Only listed fields can change, and text values are not checked.
- **Feed:** `GET /api/changes?since=` returns up to 200 changes and a cursor. A `more` flag is set when a page is full.
- **Sync:** `POST /api/clients/{name}/sync` updates the copy for that name. A non-empty X-Full header rebuilds it from the start.
- **Events:** the feed is a fixed list in the code. An event for a flight nobody is booked on is reported and changes no leg. Its id still counts as used.
- **Data:** one seeded tour, held in memory and lost on restart.
- **Tests:** stale writes, the sync cursor, repeated events, reconciliation, the field list and reset.
- **Not included:** a real booking provider, sign-in or a lasting database.
