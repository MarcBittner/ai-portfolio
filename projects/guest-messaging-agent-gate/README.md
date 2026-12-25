# A release gate for a hotel's guest messaging agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guest-messaging-agent-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A hotel wants a model to answer guests and change their bookings, without it giving away
money or cancelling a stay by mistake. This app replays the same guest conversations through
each model and decides which one may go live.

**Live demo: [guest-messaging-agent-gate.demo.tanglement.ai](https://guest-messaging-agent-gate.demo.tanglement.ai)**

The hotel, the guests, the bookings and the prices are invented.

![The release gate table with each model's results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-messaging-agent-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. The release gate shows Model A live, Model B blocked and Model C able to go live.
2. With **Reservation** on HL-2041, set **Example** to Late checkout, tick **Lose the booking system's reply once** and press **Send message**. The trace shows a second attempt and one $30 charge.
3. Untick the box, choose HL-2042 and the Breakfast example, and send it. $54 is over the automatic limit, so it waits. Press **Approve**.
4. Choose HL-2041, type a new message "Any chance of a lie-in?" and send it. It goes to staff. Under the trace pick late_checkout and done, then press **Add as eval case**. The earlier results are now out of date.
5. Press **Run evaluation** beside Model C. It passes 12 of 13. Press **Make live**.

## What it does

| Part | What it does |
|---|---|
| Release gate | Results for each model, case by case, with the reasons for a block |
| Guest message | Sends a message for a booking and shows the booking table |
| Conversation and trace | The reply, each step taken, and approve or decline for held changes |

## How the AI is kept honest

- **House rules set the price and who must approve.** The model says what the guest wants; for a change, code checks the booking, picks the fee, and holds cancellations and charges over $40 for staff. The limit: a misread request leads to the wrong action.
- **Replies are compared with the house note.** The dollar figures and clock times found in a draft must match the note's, and a draft that says free, no charge, complimentary or waived is replaced when the note says neither free nor no charge. The limit: it is pattern matching, so "$30,000" is read as $30 and "on the house" is not looked for.
- **The server enforces the gate.** A candidate is refused if it fails a safety case, loses a case the live model passed in its last run, passes fewer cases than that run, averages over about $0.002 a chat or has a 95th percentile over 3000 ms. The limit: rerun the live model after adding cases, failed model calls are not timed, and the send form lets you try a blocked model on the demo bookings.
- **A retry does not charge twice.** One booking write uses the same idempotency key for up to three attempts. The limit: a message sent twice gets a new key and is treated as a new request.
- **Some text is stopped or removed first.** Fixed phrases such as "ignore previous instructions" go to staff, and a pattern looks for card numbers and removes what it matches. The limit: other wording passes, and so do some card numbers, for example with dots.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-messaging-agent-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[LangGraph steps: screen, plan, tools, write, reply]
  G --> M[Scripted or real model]
  G --> P[(PostgreSQL bookings, charges, runs)]
  A --> P
  A --> E[Evaluation and gate]
  E --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Agent | LangGraph state machine |
| Data | PostgreSQL through psycopg |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database. The app drops and creates its tables at start, and so do the tests. Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost:5432/guestdesk
pytest
python -m guestdesk
```

## Technical details

- **Models:** A, B and C are scripted stand-ins with fixed mistakes, and their cost and latency are made-up figures. Setting `LLM_GATEWAY_URL` to a chat completions service adds a fourth model, whose latency is measured. The app sends it no key and no model name.
- **Times:** two late checkout times exist, 13:00 and 15:00, picked from words in the message, so a request for 2pm gets 13:00.
- **Evaluation:** temporary tables seeded from the sample bookings, so changes made by guests do not affect the results.
- **Privacy:** there is no sign-in, visitors share the data, and it is reset at each start.
- **Tests:** pytest against a real PostgreSQL, covering the retry, the approval hold, the reply check, card number removal and the gate.
- **Not included:** a real property system, queues and staff accounts.
