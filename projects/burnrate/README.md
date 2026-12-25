# Should this error spike wake someone up?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://burnrate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)

An on-call engineer has to tell a serious outage from slow wear on a service. This app runs a
simulated message service, measures errors and slowness against targets, decides between page,
ticket and no action, and drafts an incident summary.

**Live demo: [burnrate.demo.tanglement.ai](https://burnrate.demo.tanglement.ai)**

All traffic and faults are invented. No message is sent and nobody is paged. The demo is shared, so
another visitor's clicks change the numbers.

![The dashboard after an injected fault, with the burn rate in both windows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/burnrate/docs/main.webp)

## Try it

1. Press **Recover / reset**. It clears the counts and runs 300 healthy requests. The policy action reads none.
2. Press **Inject fast burn (8% + 450ms)**. The short window reads 17×, the long window 8.33×, and the action is ticket. Healthy traffic still dilutes the long window.
3. Press **Generate incident summary (LLM)**. You get SEV2, a summary and next steps. A model can take a while.
4. Press **Inject fast burn (8% + 450ms)** six more times. The long window passes 14.4× and the action turns to page.
5. Press **Recover / reset** to leave the demo clean.

## What it does

| Part | What it shows |
|---|---|
| Availability SLO | Share of requests without a server error, against 99.5% |
| Latency SLO | Share at 250 ms or faster, against 95% |
| Multiwindow burn-rate policy | How fast the error budget is spent in two windows, and the action |
| Operator controls | Drive traffic, run a batch task, inject a fault, reset, ask for a summary |

The error budget is the 0.5% of requests allowed to fail. A burn rate of 2× spends it twice as
fast as allowed.

## How the AI is kept honest

- **Code sets the severity.** It comes from the burn action, the budget and latency, and replaces whatever a model answers. The limit: the model's summary text is shown unchecked and can misread the numbers, and it may rewrite the next steps.
- **A page needs both windows hot.** Both rates, rounded to two decimals, must reach 14.4× to page, or 3× for a ticket. The limit: the windows count requests (all since reset, and the last 200), not minutes.
- **Code can write the summary.** The limit: a slow or odd provider reply can fail the request instead.

![An incident summary with severity and next steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/burnrate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Dashboard] --> A[Flask app]
  A --> S[Simulated sends]
  S --> M[Request counts and timings]
  M --> P[SLO and burn policy]
  P --> D[Severity and steps]
  D -->|optional| L[Model provider]
  M --> X[metrics endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, Flask, Gunicorn |
| Metrics | prometheus_client |
| Tasks | run inline, with an optional Redis list |
| Page | one static HTML file |
| Model | optional: Anthropic, OpenAI, Ollama, OpenRouter or a gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/burnrate
pip install -e ".[dev]"
pytest -q -k "not live_smoke"
gunicorn burnrate.app:app --bind 127.0.0.1:8023 --workers 1 --timeout 60
```

Then open http://localhost:8023.

## Technical details

- **Simulation:** failures come at fixed intervals. Latency is a recorded number; nothing really slows down.
- **Endpoints:** they include `/metrics` in Prometheus format, `/slo`, `/tasks` and `/healthz`.
- **Alert rules:** `deploy/k8s/prometheusrule.yaml` uses time windows of 1 hour with 5 minutes, and 6 hours with 30 minutes. They differ from the dashboard's and were not run for this page.
- **Privacy:** there is no sign-in, so anyone can inject faults or reset. Recent successful sends through the API or batch task are kept in memory and `GET /v1/outreach` shows recent ones, so do not enter real addresses.
- **Model:** a provider receives the service numbers and the steps. The page looks for Ollama on your own computer when it loads, and can use it for summaries in auto or local mode.
- **State:** counts live in one process and are lost on restart.
- **Not included:** real message sending, paging or user accounts.
