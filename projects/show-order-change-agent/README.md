# Show Order Change Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://show-order-change-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tour emails its lighting rental house: add 16 spotlights, drop 8 others. Somebody must find the gear, book a truck,
change the contract and answer. This agent does it, and stops where a person must decide.

**Live demo: [show-order-change-agent-demo.tanglement.dev](https://show-order-change-agent-demo.tanglement.dev)**

The shows, gear, prices and outside systems are invented.

![A change request, the shortage it causes and the ways to fill it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/show-order-change-agent/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. **Front truss redesign** is open: Columbus is 12 profiles short, and a $1,400 truck from Atlanta is over the agent's $1,000 limit.
2. Under **Make it hard for the agent**, press **Book it for them**. Another rep takes 10 of the 14 profiles free in Atlanta. Press **Approve and run**. The agent books nothing: the plan you approved is no longer true. The new plan needs a $2,600 truck from Denver. **How these numbers are worked out** has the sums.
3. Set **The next outside system the agent calls** to **Books it, but the answer is lost**, and press **Approve and run**. The run stops at Trucking.
4. Press **Recover the run**. The agent looks up its booking key, finds the truck, and finishes without a second one.
5. Open **How far it may go alone**, set **Largest change to the order, $** to `20000` and press **Replay the week**. One more request goes through alone, and a rep lead would have stopped it.

## Screens

| Screen | What it does |
|---|---|
| Change requests | Twelve emails, each with what was read, where the gear comes from, the checks and the steps |
| Work through the inbox | A button there: does what the limits allow, writes questions, leaves the rest |
| Paste your own email | A form there: plans any email you type against one of the ten orders |
| How far it may go alone | Replays the week under your limits, against what a rep lead would say |

## How the AI is kept honest

- **The model only reads.** Its two tools are `look_up` and `submit`. Code does the sums and the bookings.
- **A change must be backed by a quote.** Code checks that the quote is in the email, names that item and holds that number, and that the verb fits. If not, the model tries again, for at most six turns. It compares words, not meaning.
- **It goes ahead alone only on words it knows.** Code keeps a short list of plain words. "Cancel the rest" or "if it is free" is not on it, so a person sees the email. Known words in an odd order can still mislead it.
- **An email does not raise the agent's rights.** The agent has no tool for prices. It holds discounts and skipped approvals asked for in the usual words, rigging changes and unknown senders.
- **It works without a model.** Fixed rules read the email if the model is missing, slow or fails the checks. They follow plain requests only. The page says which one read it.

![A recovered run: the lost truck booking was found by its key, not made again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/show-order-change-agent/docs/detail.png)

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
| Model | A chat completions endpoint with function calling, through httpx |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Docker. The tests need Python 3.11.

```bash
docker build -t show-order-change-agent .
docker run -p 8080:8080 show-order-change-agent
# with a model: add -e LLM_GATEWAY_URL=https://your-endpoint -e LLM_API_KEY=... -e LLM_MODEL=...
# tests
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
```

## Technical details

- **Stock:** counted on the fullest day, up to two days of checking after return. Clamps, cables and haze fluid follow the fixtures.
- **Runs:** each step has a key and is saved before it is sent. A refused booking undoes the steps before it and brings a new plan. One test stops a sample run after each save. Recovery ends with one truck, one addendum and one reply.
- **Privacy:** the server keeps your copy, with emails you paste, in a temporary database. Your browser keeps one too, and hands it back after a restart. **Reset sample data** replaces both. A connected model gets the email and order lines.
- **Model settings:** `LLM_GATEWAY_URL`, and optionally `LLM_API_KEY`, `LLM_MODEL` and `LLM_TIMEOUT`.
- **Limits:** English only. The outside systems are simulated. The agent stops for some harmless emails too. Names under "Thanks," are skipped. A sender is checked by domain, so a forged address passes. The replay uses the fixed rules and invented minutes.
- **Not included:** sign-in, sending mail, links to real systems, and load calculations for rigging.
