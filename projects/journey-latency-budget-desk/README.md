# Journey Latency Budget Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://journey-latency-budget-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A customer waits too long for an AI-backed check, yet every engineering team's dashboard is
green. This desk reads the recorded requests, shows where the wait really is, and tests which
teams must change what before anyone starts work.

**Live demo: [journey-latency-budget-desk-demo.tanglement.dev](https://journey-latency-budget-desk-demo.tanglement.dev)**

The title company, its teams, models and requests are invented.

![A late request call by call, with every team inside its budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/journey-latency-budget-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The clear to close check promises 8 s and 27 of 320 requests are late. Under **One request, call by call**, one failed model call takes 9 s of a 14.13 s wait.
2. Tick **Use atlas-small for extraction/read wire instructions**. The plan is refused: the model gets 95.8% right on average, but only 88.0% on faxed or handwritten pages.
3. Press **Clear the plan**, then tick **Give up on model-gateway/chat atlas-large after 2.75 s, for every journey**. It helps one journey and sends every title commitment draft to a person.
4. Press **Find the smallest plan**. It tests 21 plans and ticks two changes for two teams. Late requests fall to 5 of 320, and neither change is enough alone.
5. Press **Write decision record** for the owners, the new budgets and the point at which to go back.

## What it does

| Part | What it does |
|---|---|
| Journey table | Promise, late requests, share ending with a person and model cost, before and after the plan |
| One request, call by call | A typical, 95th percentile or slowest request, as recorded and with the plan |
| Change list | Timeouts, attempt limits, earlier starts and model swaps, each with the team that must do it |
| Team table | What each team measures next to what the customer waits for |
| Decision record | Decision, owners, budgets and limits, as Markdown to download |
| Promises, needs and your own traces | Edit the standards file, or load OpenTelemetry traces (OTLP JSON) |

## How the AI is kept honest

- **A model swap needs proof on every slice.** The pass rate of each slice must clear the bar with 95% confidence (Wilson lower bound). A good average cannot hide a weak slice, and one lucky case proves nothing.
- **Speed never overrules quality.** With the smaller model and a shorter timeout the 8 s promise holds. The plan is still refused.
- **A promise needs enough evidence.** A binomial test sets how many late requests are allowed. With fewer than 59 requests, a 95% promise is never called proven.
- **The model writes only the covering note.** Code rejects it if a figure is not in the replay, a team is missing or the decision is wrong. Decision, budgets and limits always come from rules.
- **It works without a model.** The note is then written by rules, and the screen says which of the two you read.

![The smallest plan that keeps both promises](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/journey-latency-budget-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|plan, standards, own traces| A[FastAPI]
  A --> P[OTLP reader and checks]
  P --> R[Replay and critical path]
  S[Standards YAML] --> G[Rules: promise, person, cost, quality]
  R --> G
  G --> F[Plan search]
  G --> D[Decision record]
  D -->|covering note only| M[OpenAI-compatible model, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML, httpx |
| Front end | TypeScript, React 18, Vite |
| Data | OpenTelemetry traces and one YAML file, no database |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t journey-latency-budget-desk .
docker run -p 8080:8080 journey-latency-budget-desk
# open http://localhost:8080
```

Add `-e LLM_GATEWAY_URL=...` for a model. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Replay:** a call follows every sibling that had ended when it began, and keeps its recorded gap. With no change the replay returns the recorded times.
- **Budgets:** each step gets the same rank of its own waits, at the highest rank where the sum still fits the promise. Retries count.
- **Caution:** when a new timeout cuts a call that had succeeded, no retry was recorded, so the request counts as handed to a person.
- **Limits of the method:** steps are assumed to take as long side by side as one after the other. A failed call stays failed under another model.
- **Input:** up to 5 MB, 20,000 spans and 600 calls per request. Broken requests are left out and the reason is shown.
- **Privacy:** the server keeps no plan and no trace. The plan and edited standards stay in the browser. Your own traces are gone after a reload.
- **Search:** single changes, then pairs, then threes only if no pair holds. It stops after 160 plans or 15 seconds, and says so.
- **Tests:** times, budgets and limits worked out by hand, broken trace files, a missing or wrong model, and visitors with different plans at once.
- **Not included:** sign-in, a live link to a tracing system, and applying the changes.
