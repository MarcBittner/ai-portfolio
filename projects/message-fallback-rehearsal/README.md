# Message fallback rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://message-fallback-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company sends its customers a rich message (RCS), and an SMS when the first does not arrive. In
production some customers get both and some get nothing. This app rehearses the integration
against simulated provider faults, shows who is hit and why, and says if it may go live.

**Live demo: [message-fallback-rehearsal-demo.tanglement.dev](https://message-fallback-rehearsal-demo.tanglement.dev)**

The shop, its customers and the provider are invented.

![A rehearsal with 400 customers that must not go live, and the trace of one who got two messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/message-fallback-rehearsal/docs/screenshot.png)

## Try it

1. Open the page. It says **Do not go live yet.** Of 400 customers, 101 got it twice and 13 got nothing.
2. Under **Why it goes wrong**, press **See another customer** in the first group. The trace shows the integration, the provider and the phone side by side.
3. At the top, press **Switch on all five fixes**. The 101 becomes 12, and one limit is still broken.
4. Press **Compare waiting times**. A short wait fails on doubles and a long one on lateness. In the row for 90 s, press **Use this wait**. The page says **Ready to go live.**
5. Press **Open the handoff sheet** for the settings, the results and what to watch.

## Screens

| Screen | What it does |
|---|---|
| Rehearsal | Runs the integration for 400 customers, groups the failures by cause and compares waiting times |
| Your own log | Reads delivery receipts in CSV or JSON and finds customers with two messages, none or a late one |
| Handoff sheet | The result, the settings and what to watch, as text for the team that takes over |

## How the AI is kept honest

- **The verdict uses no model.** `relay.py` is the integration under test, and `judge` in `run.py` reads the outcome and the cause from the trace. Both are plain code with tests. The verdict is only as good as the faults you assume, and it comes from one set of 400 invented customers.
- **A model only names the columns of a log.** It sees column names, the shape of values with letters and digits masked, and short words that repeat in a column. Those are mostly statuses, but a column with a few repeated names would be sent too.
- **Its choice has to read the whole log.** Code tries the choice on each row: times must parse, statuses need a meaning, and one message id may belong to one order only. If this fails, fixed rules choose instead. A choice that passes can still be wrong, so the page shows it and the reader can change it.
- **It works without a model.** Fixed rules then choose. They know common names only, so the reader may have to correct them. The page says who chose.

![With the fixes on, the waiting times that pass and fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/message-fallback-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[Integration under test, relay.py]
  R <--> P[Provider and phones with faults, provider.py]
  P --> T[Trace of each customer]
  R --> T
  T --> J[Outcome, cause and limits, run.py]
  A --> L[Log reader, logs.py]
  L -->|names and shapes| M[Language model, or fixed rules]
  M --> C[Check on each row] --> L
```

## Stack

| Layer | Choice |
|---|---|
| Integration, provider and API | Python 3.11, FastAPI |
| Page | TypeScript, React 19, Vite 7 |
| Model | An OpenAI-compatible address, optional, called with httpx |
| Tests | pytest with a scripted provider and a small HTTP server as the model, Vitest for the handoff sheet |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/message-fallback-rehearsal/web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=https://your-model-address   # optional
uvicorn rehearsal.main:app --port 8080
```

## Technical details

- **The five fixes** are code paths in `relay.py`: one idempotency key for each message, callbacks taken once and not backwards, an HMAC signature check, a cancel before the SMS, and the wait time of a 429 answer. Each has a test with the fix off and on.
- **The faults** are timeouts after the provider took the request, callbacks that repeat, come late or get lost, phones without data, a rate limit and forged callbacks. Their rates are assumptions. **Change the faults** sets most of them. That a cancelled message arrives all the same in 15% of cases is fixed in `provider.py`.
- **Time is simulated.** The integration runs against an event loop with its own clock, not over a network. The same settings give the same result. 90 s meets the limit for doubles exactly, with 6 of 400. In a test with seven other sets of customers, six pass and one has one late message too many.
- **Privacy:** a pasted log is read in memory and not stored. Settings stay in the browser.
- **Limits:** a log holds at most 20,000 entries. It shows receipts, not phones, so a lost receipt looks like a lost message. An order number has to stand for one notice. At most 60 model calls an hour. `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional.
- **Not included:** sign-in, voice, email, and a connection to a real provider.
