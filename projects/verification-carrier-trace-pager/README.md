# Who to wake when phone checks fail

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://verification-carrier-trace-pager.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A phone-based identity check relies on answers from mobile carriers. When checks start failing, the on-call engineer needs to know whether to wake someone, and whether the fault is the carrier's or ours. This page answers from the error rate and from request traces, and allows the fix they point to.

**Live demo: [verification-carrier-trace-pager.demo.tanglement.ai](https://verification-carrier-trace-pager.demo.tanglement.ai)**

All carriers and traffic are invented.

![One carrier over the paging threshold, with the failing span outlined](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/verification-carrier-trace-pager/docs/main.webp)

## Try it

1. The page opens on **One carrier timing out**. Carrier Coast is the one over the paging threshold, and the trace outlines the call to it, though a note says its status page shows all is well.
2. Press **Ask the model**. A usable reply shows the answer and whether it was accepted. With no model connected, a note says so.
3. Open **Our own deploy broke it** and press **Route that carrier's lookups to the backup data source**. It is refused: the failures start in our own risk-score service.
4. Open **Every carrier at once**, then **Three-minute blip** (stay quiet) and **Slow leak on one carrier** (a ticket).
5. Press **Run the eval**, then **Show the alert rules**.

## What it does

| Part | What it does |
|---|---|
| Should anyone be paged? | One headline decision for the whole API, and a 1 hour burn rate for each of three carriers |
| Where is it failing? | An example trace and, unless the decision is to stay quiet, the share of bad traces explained by one hop and, when named, one carrier |
| Second opinion from a model | Sends a one-line summary of two traces, counts and the on-call notes to a model |
| Apply a fix (simulated) | Six choices; the one that fits the paging decision and the traces is allowed |
| Run the eval | Scores five labelled scenarios and four bad model answers |
| Show the alert rules | Alert rules as YAML, per carrier |

## How the AI is kept honest

- **Code picks the fix.** The fix buttons do not read the model's answer. Fixes are simulated, so nothing is rolled back or rerouted.
- **The fix has to fit the traces.** Failover is refused when bad requests start in our scoring service or on the outbound network. Unless the decision is quiet, a share below 60% allows only a hand over to a person.
- **Two windows have to agree before a page.** A long and a short window must both burn too fast. The rates come from a formula over the invented fault, not from the sampled traces.
- **The headline follows the whole API.** In the slow leak, the Carrier North tile reads "page" while the headline says to open a ticket. The fix gate follows the headline.

![A carrier failover refused because our own release caused the errors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/verification-carrier-trace-pager/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[sim.py: traffic and traces] --> R[slo.py: burn rates]
  S --> T[attribute.py: hop, fix, gate]
  R --> A
  T --> A
  A -->|Ask the model| I[investigate.py: check answer]
  I --> L[llm.py]
  L -->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with inline script |
| Traces | generated trace and span records; no tracing library |
| Alerts | evaluated in Python; alert rules as text, with no monitoring server |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://127.0.0.1:8000.

```bash
cd projects/verification-carrier-trace-pager
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
python -m carriertrace.evaluate
uvicorn carriertrace.api:app --port 8000
```

## Technical details

- **Objective:** 99.9% of checks succeed. A page fires above 14.4 times the sustainable rate over 1h and 5m, or 6 times over 6h and 30m. A ticket fires above 1 time over 3d and 6h.
- **Attribution:** the trouble starts at a failed span with no failed child, or else the slowest span with no children. A carrier is named when it holds at least 80% of that hop's bad traces.
- **Privacy:** with a gateway set, the model button sends it trace summaries, counts, the scenario notes and the `x-forwarded-for` address, if there is one.
- **Model failures:** no gateway, an offline tier, an error status or no reply gives a note on the page. A JSON reply with no choices that is not marked offline fails the request.
- **Storage:** none. Traces are rebuilt from a fixed seed for each scenario.
- **Not included:** real carriers, a tracing collector, a pager.
