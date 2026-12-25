# Firm engagement board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://firm-engagement-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

The owner of an accounting firm needs to know what is stuck waiting on a client, what may miss
its date, and what has not been billed. This board shows all three and drafts the reminder to
the client.

**Live demo: [firm-engagement-board.demo.tanglement.ai](https://firm-engagement-board.demo.tanglement.ai)**

The firm, staff and clients are invented.

![The engagement board with stages, totals and team workload](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-engagement-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. The board shows each engagement by stage, with totals above and open hours per person below.
2. Open **Alder Dental Group**. It is at risk: due in five days with two documents missing, so its first task reads **Needs documents**.
3. Press **Draft follow-up with AI**. You get an email that names both missing documents, with a line saying who wrote it. Nothing is sent.
4. Press **Mark received** on both documents. The card moves to "In progress". Then press **Complete** on the first task.
5. Press **Log time**. Unbilled value rises by one hour at the engagement owner's rate.

## What it does

| Part | What it does |
|---|---|
| Board | Engagement cards in four stages, each with a risk mark and a count of any missing documents |
| Totals | Open engagements, waiting on client, at risk or overdue, unbilled time |
| Engagement panel | Tasks, client documents, the draft email, time entry and unbilled value |
| Team workload | Open hours per person against their week |
| Reset sample data | Restores the invented firm |

## How the AI is kept honest

- **A model draft is checked before you see it.** It must name each missing document, use the word "upload", "send", "share" or "provide", and avoid the words "attached", "enclosed" and "attaching" and the phrase "please find". A draft that fails is swapped for the firm template. The limit: these are word checks. An invented fee or date passes, so does "I attach", and formatting can hide a word.
- **The screen says who wrote the draft.** Under the text it shows the source and the result of the check, and you can edit the text. The limit: for any draft that is not accepted the source reads "Firm template (no model)", even if a model wrote a rejected one, and an edit is not checked again.
- **Stage and risk are computed from the work.** They come from tasks, documents and the due date, and are not stored. With work left past its date it reads "overdue". Before that it is at risk when a document is missing within 7 days of the date, or more than 2 hours of work remain per calendar day. The limit: these are fixed rules of thumb.
- **The server holds the task order.** A task is refused while an earlier one is open, and a task that needs documents is refused while one is missing. The limit: there is no sign-in, so a visitor can mark a document received.

![A drafted follow-up naming the missing documents](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-engagement-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[rules.py: stage and risk]
  A --> D[(PostgreSQL)]
  A --> F[ai.py: draft and check]
  F -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | PostgreSQL 15 in the container, through psycopg with parameterised SQL |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest against a real PostgreSQL, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer, Node 22, and an empty PostgreSQL database. The app and its tests drop and recreate their six tables in that database, so do not point them at one you care about. Put your own user, password and database name in the address.

```bash
cd projects/firm-engagement-board
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
export DATABASE_URL=postgresql://user:password@localhost:5432/firmboard
pytest
python -m firmboard
```

Then open http://localhost:8080. The API reference is at `/docs`.

## Technical details

- **Data:** due dates are set relative to the day of the reset. Visitors to the live demo share one database.
- **Container:** the image starts its own PostgreSQL, or uses `DATABASE_URL` when set. Sample data is rebuilt at each start.
- **Privacy:** when a gateway is set, it receives the contact's first name, the service, due date, missing document names and the sender's name. The first address in the forwarding header goes with it as a visitor id.
- **Model fallback:** with no gateway set, or one that refuses the connection, you get the template. Some malformed replies or gateway addresses are not handled and the request fails.
- **Time entry:** the hours field on the page is set from 0.25 to 24. The server does not hold the lower bound, and a value such as 0.001 causes an error.
- **Not included:** sign-in, multiple firms, sending email, billing and schema migrations.
