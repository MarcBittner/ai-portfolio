# Show Order Change Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://show-order-change-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tour emails its lighting rental house: add 16 spotlights, drop 8 others. Somebody must find the gear, book a truck,
change the contract and answer. This agent does those steps, and stops where a person must decide.

**Live demo: [show-order-change-agent-demo.tanglement.dev](https://show-order-change-agent-demo.tanglement.dev)**

The shows, gear, prices and outside systems are invented.

![A change request, the shortage it causes and the ways to fill it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/show-order-change-agent/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. **Front truss redesign** is open: Columbus is 12 profiles short, and a $1,400 truck from Atlanta is over the agent's $1,000 limit.
2. Under **Make it hard for the agent**, press **Book it for them**. Another rep takes 10 of those profiles. Now press **Approve and run**. The agent books nothing, because your approval was for a plan that is no longer true. The new plan needs a $2,600 truck from Denver.
3. Set **The next outside system the agent calls** to **Books it, but the answer is lost**, and press **Approve and run**. The run stops at Trucking.
4. Press **Recover the run**. The agent asks for its booking key, finds the truck, does not book a second one, and finishes the contract and the reply.
5. Open **How far it may go alone**, set **Largest change to the order, $** to `20000` and press **Replay the week**. One more request goes through alone, and it is a mistake.

## Screens

| Screen | What it does |
|---|---|
| Change requests | Twelve emails, each with what was read, where the gear comes from, every check, and the steps of the run |
| Work through the inbox | A button there: does what the limits allow, writes questions to customers, leaves the rest |
| Paste your own email | A form there: plans any email you type against one of the ten orders |
| How far it may go alone | Replays the week under your limits, against what a rep lead would say, and names the best single change |

## How the AI is kept honest

- **The model only reads.** It has two tools, `look_up` and `submit`. Code finds the gear, does the sums and makes the bookings.
- **Each change needs a quote.** Code checks that the quote is in the email, names that item and holds that number, and that the verb fits. A wrong reading goes back to the model with the reason, for at most six turns.
- **Nothing is dropped in silence.** A number or date that no change accounts for, or an item named next to a word like add or drop, stops the agent and is shown to a person.
- **An email cannot raise the agent's rights.** Requests for a discount or to skip approval are held. So are rigging changes and unknown senders, whatever the limits are.
- **It works without a model.** Fixed rules read the email if the model is missing, slow or fails the checks. The page says which of the two you see.

![A run that stopped at the trucking step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/show-order-change-agent/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  E[Email] --> M[model.py: tool loop]
  E --> R[reader.py: fixed rules]
  M --> C[check.py: held against the email]
  R --> C
  C --> P[plan.py: gear, cost, limits]
  S[stock.py: free units by day] --> P
  P --> A{Within limits?}
  A -->|yes| X[run.py: steps with keys]
  A -->|a person agrees| X
  X --> D[(SQLite)]
  P --> L[replay.py: the week under other limits]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Data | SQLite, one document for each visitor |
| Model | Any OpenAI-compatible endpoint with function calling, through httpx |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t show-order-change-agent .
docker run -p 8080:8080 show-order-change-agent
# with a model: add -e LLM_GATEWAY_URL=https://your-endpoint
# tests
pip install -e ".[dev]"
ruff check src tests
pytest -q
```

## Technical details

- **Stock:** counted by the worst day, from the truck leaving to two days of checking after return. Clamps, safety cables, multicable and haze fluid follow the fixtures.
- **Runs:** each step is written down before it is sent and has its own key. A refused booking takes back the steps before it and brings a new plan. A test stops the process after every save and checks that recovery ends with one truck, one addendum and one reply.
- **Privacy:** the server keeps your copy, with any email you paste, in a temporary database. Your browser keeps one too, and hands it back if the server slept. **Reset sample data** replaces both. With a model connected, the email and order lines go to that endpoint.
- **Model settings:** `LLM_GATEWAY_URL`, and optionally `LLM_MODEL` and `LLM_TIMEOUT`.
- **Limits:** English only. The fixed rules read plain requests and hold what they do not follow. Discounts, doubts and skipped approvals are found by their usual words. A sender is checked by domain, which does not stop a forged address. The replay uses the fixed rules, twelve requests and invented minutes.
- **Not included:** sign-in, a mailbox, sending mail, links to a real rental or trucking system, and load calculations for rigging.
