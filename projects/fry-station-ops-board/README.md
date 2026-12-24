# Fry Station Ops Board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fry-station-ops-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A restaurant company with robot fry stations needs to know which stores are cooking, which
are stopped and which have gone quiet. This board turns the raw messages from each station
into that answer for one shift, and says what to do about each fault.

**Live demo: [fry-station-ops-board-demo.tanglement.dev](https://fry-station-ops-board-demo.tanglement.dev)**

The stores, the shift and every reading are invented.

![Five stores, worst first, with a grey gap in one store's timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fry-station-ops-board/docs/main.webp)

## Try it

1. Press **Reset sample shift**. **Airport Plaza** comes first under **Stores, worst first**, with the status **No signal**. Its timeline is grey from 12:05 to 13:20.
2. Press **Upload buffered readings**. The store's gateway sends what it held back: 106 accepted, 6 already held, 2 rejected. The grey gap fills in, and a basket jam from inside it appears under **Faults and what to do**.
3. Press **Upload buffered readings** again. Nothing is accepted twice, and no store figure changes.
4. Press **Mill Road**. Three camera faults stopped it for 47 minutes, and each one has an action beside it.
5. Press **Write shift report with AI**. The line under the report says who wrote it and what the check found.

## What it does

| Part | What it does |
|---|---|
| Uptime while reporting | Totals for the fleet: uptime, baskets cooked, baskets lifted late and minutes with no signal |
| Stores, worst first | Silent stores on top, then stores that need attention, then the rest |
| Station timeline | The whole shift for one store as running, fault or no signal |
| Baskets by hour | Baskets cooked against the forecast |
| Faults and what to do | Each fault with its time, its length and the action to take |
| Shift report | A few sentences for the restaurant manager, drafted by a model. Some stores get a fixed text, because the draft failed the check |
| Data pipeline | Readings stored, resends ignored, and the latest rejected readings with the reason |

## How the AI is kept honest

- **Figures are compared with the data.** The model gets the store's figures as text. A draft is refused when a number is neither in that text nor the count of faults, or when the check cannot match it to the words around it. A real number in a wrong sentence can still pass, and so can "a third". Most claims without a number, such as "none were late", are not checked.
- **It may not claim a repair.** A draft that says fixed, resolved, repaired or solved is refused, because the data does not record that.
- **Silence has to be mentioned.** If a store had minutes with no signal, a draft that leaves out the signal is refused.
- **There is always a report.** When a draft fails or no model answers, a fixed template writes the report from the same figures, and the page says why.
- **Silence is never counted as uptime.** A minute with no heartbeat and no open fault is neither running nor stopped. It is left out of the uptime figure and shown on its own.

![A shift report where the model's draft was refused and the fixed text was used](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fry-station-ops-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Station messages] -->|POST /api/ingest| V[Check each message]
  V -->|good readings, or the reason| D[(PostgreSQL)]
  D --> Q[SQL for states, uptime and hours]
  Q --> A[FastAPI]
  A --> B[React page]
  A -->|figures as text| M[Language model]
  M --> C[Number and wording check]
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Data | PostgreSQL 15 through psycopg |
| AI | a chat completions endpoint set in `LLM_GATEWAY_URL`, one that needs no key and no model name |
| Tests | pytest against a real PostgreSQL, Vitest for the fleet totals |

## Run it

Needs Python 3.11 or newer, Node 22 and an empty PostgreSQL database. The app drops and rebuilds its own tables each time it starts.

```bash
export DATABASE_URL=postgresql://localhost/postgres
# optional, for the AI report: export LLM_GATEWAY_URL=https://...
cd web && npm ci && npm test && npm run build && cd ..
pip install -e '.[dev]'
pytest
python -m fryboard   # opens on port 8080
```

## Technical details

- **Messages:** each one is checked on its own for a known kind, a known fault code and a time inside the shift, so one bad reading never drops the batch. Store and message id form the key, so a resend is stored once.
- **Status:** a store is silent from 15 minutes without a signal, and needs attention from 30 minutes of faults.
- **Limits:** a batch holds at most 2,000 messages, and each store's buffer is capped.
- **Privacy:** the report sends the store's figures to the model endpoint, with the caller's forwarded network address as a visitor id.
- **Data:** made by fixed rules, so every reset shows the same shift. All visitors share one database.
- **Tests:** they cover silence, resends, bad messages, the report check, and resets while others read and write.
- **Not included:** sign-in, live streaming and a real station protocol.
