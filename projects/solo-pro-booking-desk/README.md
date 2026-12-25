# Booking, payments and messages for a solo groomer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://solo-pro-booking-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For a mobile dog groomer who runs the business from a phone. One app shows who is next, takes card
payments, holds a risky one for a look and drafts replies to clients.

**Live demo: [solo-pro-booking-desk-demo.tanglement.dev](https://solo-pro-booking-desk-demo.tanglement.dev)**

The business, people and pets are invented and no real money moves.

![Today's appointments with a charge button on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/solo-pro-booking-desk/docs/main.webp)

## Try it

Press **Start over** first, because visitors share one business.

1. On **Today**, set **Pay with** to **New card, different ZIP** and charge Juno. The payment is held. Then choose **Card that failed 3 times today** and charge Tank: it is blocked.
2. On **Money**, press **Release**, then **Resend webhook** on the same row. It says the webhook came twice and the ledger is unchanged.
3. Under Cash advance, set **What if I had more disputes** to 5 more: the offer goes away. Set it back to 0 more and press **Take the advance**.
4. On **Book**, set **Repeat** to **Every 2 weeks** and press the first open time. You see four results and a calendar download.
5. On **Messages**, press **Move booking and send** under Dana. Then open **Automate** and press the send button under the reminder.

## Screens

| Screen | What it does |
|---|---|
| Today | The day's visits, what is left to collect and card charges |
| Book | Times with prices, single or repeating |
| Money | Recent charges, a ledger summary and the cash advance offer |
| Messages | Client threads, with a draft where the last message is the client's |
| Automate | Reminder, win back and waiting list texts, each with a switch |

## Why it is built this way

- **The database keeps a groomer or van from being booked twice.** Exclusion constraints stop one groomer, van or table holding two visits at once. Two bookings at the same hour can still both succeed, with different groomers and equipment.
- **Money is kept in whole cents.** Each payment's ledger lines add to zero. The card processor is simulated.
- **A repeated webhook moves nothing.** The webhook address refuses a bad signature, and events are remembered by id. The signing key is a demo key in the source.
- **Payment holds show their reasons.** Card risk is a short list of rules with points: review from 40, block from 70. It is not a trained fraud model.
- **The assistant drafts replies and you send them.** A model may reword a draft. A check catches some changed amounts and times, not all, so read it first. Waiting list offers are sent without a press.

![The Money screen with a held payment and the advance offer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/solo-pro-booking-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> R[Price, risk and offer rules]
  A --> D[(PostgreSQL)]
  A -.->|draft only| M[Language model gateway]
  A -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite, laid out for a phone |
| Server | Python, FastAPI, pydantic, uvicorn |
| Database | PostgreSQL through `psycopg`, with the `btree_gist` extension |

## Run it

Needs Python 3.11, Node 20 and a throwaway PostgreSQL 15 server with `btree_gist`. The app drops and rebuilds its tables.

```bash
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
pytest
python -m prodesk
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway that needs no model name or key. Without it the built-in wording is used.

## Technical details

- **Data:** six clients and past card payments generated from a fixed seed. The sample day is rebuilt on a new date, and **Start over** restores it.
- **Cash advance:** it needs 3 months of card history, an average of $1,500 a month over 90 days and disputes at or under 1%. A sales drop can halve it. Taking it is recorded, and no money is paid out.
- **Privacy:** the reply draft, which can name the client and pet, goes to the model when you ask for a rewrite.
- **Container:** the image starts its own PostgreSQL unless `DATABASE_URL` is set.
- **Not included:** sign-in, real card processing, real text messages, two-way calendar sync, travel time and lending compliance checks.
