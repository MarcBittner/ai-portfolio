# slo-kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slo-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person on call needs to know fast how bad a failing service is and what to do next.
This app runs a pretend message service, lets you break it, and turns the damage into a
severity, a short summary and a list of steps.

**Live demo: [slo-kit.demo.tanglement.ai](https://slo-kit.demo.tanglement.ai)**

The traffic and the failures are invented. No message is really sent.

![The dashboard with operator controls, request numbers and both service targets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slo-kit/docs/main.webp)

## Try it

1. Press **Healthy traffic**. It resets the service and runs 300 requests. Both targets read healthy.
2. Press **Inject an incident**. It adds a 20% error rate and 900 ms of delay. The error budget, the share of requests allowed to fail, drops to zero with a burn rate of 40.
3. Press **Generate incident summary**. With no model, you see SEV1, a summary built from the numbers and runbook steps.
4. Press **Reset**. The counts go to zero and both targets read "no data". The old summary stays on screen.

## What it does

| Part | What it does |
|---|---|
| Operator controls | Load size, error rate and delay |
| RED metrics | Requests and error rate since the last reset, and p50 and p95 latency over the latest 5,000 requests |
| Availability SLO | Target of 99.5% of requests without a server error, with budget left and burn rate |
| Latency SLO | Target of 95% of requests within 250 ms |
| Incident summary | Severity, a short summary and next steps |
| Recent traces | The latest requests with id, duration and status |

## How the AI is kept honest

- **Code sets the severity, not the model.** It comes from burn rate, budget left and the latency target, and overwrites what the model said. The limit: the model's summary and steps are not checked against the severity, so they can disagree with it.
- **One simulated send feeds both metrics and traces.** Both are recorded in the same step. Only sends and load runs count, not dashboard reads, and traces keep just the last 200.
- **A fresh run repeats itself.** Failures fall on a fixed count, such as every 5th request at 20%. The count is rounded, so at 70% each request fails.
- **The summary works with no key.** A template writes it from the same numbers. A model reply of an unexpected shape can still fail the request.

![An incident summary with its severity and runbook steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slo-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser dashboard] --> A[FastAPI app]
  A --> S[service.py: simulated sends and faults]
  S --> M[metrics.py registry]
  S --> T[tracing.py spans]
  M --> L[slo.py: budget and burn rate]
  L --> I[incident.py: severity and steps]
  M --> I
  T --> I
  I --> R[llm.py: provider chain or template]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One HTML file with its own browser script |
| AI | Optional: Anthropic, OpenAI, Ollama, OpenRouter or a model gateway, with a template as the last step |
| Data | Request counts, traces and sent messages held in memory |
| Tests | pytest, with Ruff for linting |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/slo-kit
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

By default the server listens on http://127.0.0.1:8011. `./run.sh demo` prints a healthy run, an incident and a recovery in the terminal.

## Technical details

- **Which model:** with the page on auto, the server follows `LLM_MODE`. Text the page brings from your Ollama skips this.
- **Ollama on your machine:** the page looks for it from your browser. In auto or local mode it sends it the snapshot and posts the summary text back. The server does not check what it says. Other callers can post such text too.
- **Privacy:** with a hosted provider, the snapshot of the invented traffic is sent to that provider.
- **Shared state:** visitors share one set of counters, so **Reset** clears them for everyone. With the built-in load size, opening the page also runs a load, under whatever fault is on.
- **Endpoints:** `/metrics` gives Prometheus text, `/slo` the targets, `/traces` the spans and `/evals` scores the summary on labelled snapshots.
- **Extras:** `docs/runbook.md` is a one-page runbook. `deploy/terraform/main.tf` and `deploy/github-actions/deploy.yml` are examples that this repository does not run.
- **Limits:** a load above 5,000 or an error rate above 100% is refused, and the page can still report success. There is no login and no real tracing exporter. A server restart clears the counters, traces and messages.
