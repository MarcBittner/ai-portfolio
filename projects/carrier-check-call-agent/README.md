# Carrier check call agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://carrier-check-call-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A shipper wants to know where its freight is. When a truck stops reporting, someone has to
phone the carrier, note the answer and pass it on. This agent asks, reads the reply, checks
that it can be true, updates the load and tells the shipper.

**Live demo: [carrier-check-call-agent-demo.tanglement.dev](https://carrier-check-call-agent-demo.tanglement.dev)**

The data is invented. The phone call is a text box where you play the carrier.

![The load table, a finished check call with its three checks, and the run trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-check-call-agent/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Call carrier** on load LD-4821. The agent asks where the truck is and when it will deliver.
2. Press **Clear answer**, then **Send reply**. The load turns **On time**, three checks pass, and the run trace lists each step.
3. Press **LD-5107**, tick **Shipper system is down**, then **Call carrier**, **Clear answer**, **Send reply**. The run stops at `send_update`. Press **Retry failed step**. That step runs again, and the count of shipper updates goes from 0 to 1.
4. Untick the box. Press **LD-5344**, **Call carrier**, **Impossible ETA**, **Send reply**. The call is **Held for a person**. Press **Close without change**.
5. Press **LD-5620**, **Call carrier**, **No ETA**, **Send reply**. The agent asks a follow-up. Press **ETA only**, then **Send reply**.

## What it does

| Part | What it does |
|---|---|
| Load table | Lane, carrier, appointment, last position, ETA and status for each load |
| Call panel | The agent's question, ready-made replies, a text box, and the check results |
| Held for a person | Shows why, with **Approve update** and **Close without change** |
| Run trace | The steps of a call, and the shipper updates sent for it |

## How the AI is kept honest

- **Rules read the reply first.** A model is asked when the rules find no city or no arrival time. If the call times out, gets an HTTP error or returns plain text, the rules result stands, though some malformed answers still fail the step. With no `LLM_GATEWAY_URL` set, rules do all the reading.
- **The model's city and time are filtered.** A city must be on a built-in list and its letters must appear in the reply, even inside another word. A time is dropped unless the reply has text that looks like a time. The limit: that test is loose, and it does not check that the model read the time correctly.
- **Three checks run before the agent saves on its own.** Same load, a city that adds no more than 150 miles to the lane, and an ETA the truck can reach. A failed check holds the call for a person, who can approve it. The rules read only the first load number in a reply, written like LD-9310 or LD9310, and a later reply's number replaces it.
- **A call sends at most one shipper update.** The database keys updates by call, so **Retry failed step** cannot add a second. Pressing **Call carrier** again starts a new call, which can send another update for the same load.
- **A waiting call keeps its state.** The graph pauses for a carrier or a reviewer, with its state in PostgreSQL, and resumes where it stopped. A restart of the app or **Reset sample data** clears it.

![A call held for a person after the arrival time check failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-check-call-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> G[LangGraph call graph]
  A --> D[(PostgreSQL)]
  G --> D
  G --> R[reader.py: rules]
  G --> C[checks.py]
  R -->|when rules miss| M[Model endpoint, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Call flow | LangGraph with its PostgreSQL checkpointer |
| Data | PostgreSQL, through psycopg |
| Page | React 18, TypeScript, Vite |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or newer, Node (the image uses 22) and an empty PostgreSQL database. The tests and every start of the app drop and rebuild its tables there.

```bash
cd projects/carrier-check-call-agent
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm run build && cd ..
python -m checkcall
```

The `Dockerfile` builds the page and bundles PostgreSQL 15.

## Technical details

- **Privacy:** there is no sign-in and visitors share one database. A reply you type is stored until a reset or restart, and other visitors can read it. With a model configured, it can also be sent to that endpoint. Do not type real data.
- **Model endpoint:** the app posts to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no key and no model name.
- **Limits:** a reply holds up to 400 characters. If the city or time is still missing after two replies, a person takes over. City names are matched against a built-in list, ignoring states and nearby words, so "West Memphis" reads as Memphis, TN. Distances are straight lines, and the sample clock is fixed.
- **API:** data routes under `/api`, with a check at `/health`.
- **Not included:** telephony or speech, accounts, a road network.
