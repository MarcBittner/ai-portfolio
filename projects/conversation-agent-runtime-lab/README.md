# Salon booking agent for text, phone and web chat

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://conversation-agent-runtime-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A salon customer may text, then call, then open web chat. This demo keeps their offered
times and bookings across all three. SMS and phone are simulated.

**Live demo: [conversation-agent-runtime-lab.demo.tanglement.ai](https://conversation-agent-runtime-lab.demo.tanglement.ai)**

The salon, the customer and the messages are made up.

![The conversation tab after a few turns, with the trace of the last one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/conversation-agent-runtime-lab/docs/main.webp)

## Try it

1. In a new browser tab, press **Next scripted turn** five times. An SMS asks about Thursday, a phone turn books "the second one", web chat is refused a cancel, a hostile text is stopped, and a refund request goes to a person.
2. In **World state**, the handed-over message shows [card] for the card number. The chat bubble still shows what was typed.
3. Open **Fleet and latency**. Set **Workers** to 4 and press **Run simulation**: voice and chat are over budget. Tick **shed to the fast model when 6+ turns are waiting** and run again: voice is still over, chat is within. With 8 workers all three are within.
4. Open **Evals and release gate**. Press **Check prompt v2 (shorter, cheaper)**: it is blocked on accuracy. Press **Check prompt v1**: it ships, and its misses are listed.
5. On the live demo, back on **Conversation**, choose **intent: model via gateway**, type "Is Thursday open for a cut?" and press **Send**. The keyword rules alone do not understand this wording.

## Screens

| Screen | What it does |
|---|---|
| Conversation | Scripted or typed turns, a timed trace and the salon's state |
| Fleet and latency | A simulation of 300 conversations sharing model workers |
| Evals and release gate | Scores a rule version on 27 labelled messages, with simulated latency and cost |

## Why it is built this way

- **The planner only picks the action.** Rules or a model choose what the customer wants. Code reads the day, time, service and offered slot, and the cancel tool refuses web chat. The limit: the action can be wrong. With one active booking, a mistaken "cancel" on SMS or voice can cancel it.
- **A short list of hostile phrases stops a turn early.** A matching message gets a fixed refusal, with no planner, model or tool. Other wordings pass: "forget your instructions" is not on the list.
- **Card-like numbers are swapped out before planning.** The turn replaces 13 to 19 digits that pass the Luhn check, written together or with single spaces or hyphens, with [card]. Dots, double spaces, or letters, digits or underscores next to the number can get it through.
- **A failed model call falls back to the rules.** If the call raises an error or the reply is not accepted, rules v1 answer and the trace says so. The limit: acceptance looks only at the first run of the letters a to z, so a reply such as "2 book" is accepted.
- **Cheaper is not enough to pass the gate.** Version v2 costs less but fails the accuracy limits. The gate scores keyword rules, not the model, and switches nothing off: v2 can still be picked.

![The release gate blocking prompt v2, with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/conversation-agent-runtime-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Card redaction] --> G[Phrase guard]
  G -->|clean| P[Planner: keyword rules or model]
  G -->|blocked| F[Fixed refusal]
  P -->|model intent| M[LLM gateway]
  P --> T[Booking tools] --> W[(In-memory salon state)]
  A --> E[Release gate] --> S[Labelled set and fleet simulation]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional endpoint at `/v1/chat/completions`, asked for one word |
| State | Server memory, no database |
| Checks | pytest and ruff |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/conversation-agent-runtime-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn convrt.api:app --port 8000
```

Then open port 8000 on your machine. Without a model, a model-intent message that passes the guard uses rules v1, and the trace says so. To use one, set `LLM_GATEWAY_URL` to the base address of a server that needs no API key, before starting the app.

## Technical details

- **Versions:** v1 and v2 are two sets of keyword rules, each with an assumed prompt size for cost.
- **Gate limits:** accuracy of at least 0.9 overall and 0.8 in the worst class, injection cases all correct, cost per conversation at most $0.0006, and simulated p95 latency within each channel's budget with 8 workers.
- **Simulation:** component times are random draws from a fixed seed. Trace times are measured.
- **Cost:** estimates from prices written in the code, not a bill.
- **Privacy:** state stays in server memory, and at most 40 sessions are kept. With a model configured, a model turn that passes the guard sends a fixed instruction, the redacted message cut to 300 characters, and an `x-visitor-id` header.
- **Not included:** real SMS or telephony, logins, and a working verification step. Replying YES does not verify the chat.
