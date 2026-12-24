# Journey Latency Budget Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://journey-latency-budget-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A customer waits too long for an AI-backed check, yet every team's dashboard is green. This desk
reads recorded requests, shows where the wait really is, and tests which teams must change what.

**Live demo: [journey-latency-budget-desk-demo.tanglement.dev](https://journey-latency-budget-desk-demo.tanglement.dev)**

The title company, its teams, models and requests are invented.

![A late request call by call, with every team inside its budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/journey-latency-budget-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The clear to close check promises 8 s and 27 of 320 requests are late. Under **One request, call by call**, one failed model call takes 9 s of a 14.13 s wait.
2. Tick **Use atlas-small for extraction/read wire instructions**. The plan is refused: the model gets 95.8% right on average, but only 88.0% on faxed or handwritten pages.
3. Press **Clear the plan**, then tick **Give up on model-gateway/chat atlas-large after 2.75 s, for every journey**. Late requests in the first journey drop to 13, still too many, and every title commitment draft ends with a person.
4. Press **Find the smallest plan**. It tests 21 plans and ticks two changes for two teams. Late requests fall to 5 of 320, and neither change is enough alone.
5. Press **Write decision record** for the owner of each change, the new budgets and the point at which to go back.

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

- **A model swap needs proof on each slice of the evaluation.** The pass rate must clear the bar with 95% confidence (Wilson lower bound), so a good average hides no weak slice. Limit: the counts come from your standards file; the desk runs no evaluations.
- **Speed does not overrule quality.** With the smaller model and a 2.75 s timeout the 8 s promise holds, and the plan is still refused. Limit: you set the bar.
- **A promise needs enough evidence.** A binomial test sets how many late requests are allowed. With fewer than 59 requests, a 95% promise is not called proven. Limit: a plan is judged on the requests that suggested it; the first new week is the real test.
- **The model writes only the covering note.** Code rejects it if a figure is not in the replay, a team is missing or the decision is wrong. Limit: a right figure in the wrong sentence is not noticed.
- **It works without a model.** Rules then write the note, and the screen says which of the two you read. Limit: a silent model costs up to 25 seconds first.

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
| Data | OTLP JSON traces and one YAML file, no database |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t journey-latency-budget-desk .
docker run -p 8080:8080 journey-latency-budget-desk
# open http://localhost:8080
```

For a model, pass `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`, as environment variables.

## Technical details

- **Replay:** a call follows the siblings that had ended when it began, and keeps its gap. With no change the replay returns the recorded times.
- **Budgets:** steps share one rank of their waits, the highest whose sum fits the promise. Retries count.
- **Caution:** a good call cut by a new timeout has no recorded retry, so its request counts as handed to a person.
- **Limits of the method:** steps are assumed to run as fast side by side as in turn. A failed call stays failed under another model.
- **Input:** up to 5 MB, 20,000 spans and 600 calls per request. Broken requests are left out, with the reason.
- **Privacy:** the server keeps no plan and no trace. A connected model gets figures, step and team names, and the visitor address the proxy reports. Plan and standards stay in the browser; own traces go with a reload.
- **Search:** single changes, pairs, then threes if nothing holds. It stops after 160 plans or 15 seconds, and says so.
- **Tests:** hand-worked cases, broken trace files, a missing or wrong model, two visitors at once.
- **Not included:** sign-in, a live tracing link, applying the changes.
