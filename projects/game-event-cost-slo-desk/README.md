# Game event cost and SLO desk

[![Live demo](https://img.shields.io/badge/live-demo-brightgreen)](https://game-event-cost-slo-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.11-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)

A games company pays for each event its games send: taps, ad views, purchases. This app finds cheaper pipeline settings on AWS and Snowflake, and refuses a saving that would lose events or make dashboards late.

**Live demo: [game-event-cost-slo-desk-demo.tanglement.dev](https://game-event-cost-slo-desk-demo.tanglement.dev)**

All traffic is invented and prices are illustrative list prices.

![A day of events with a tournament peak, and a cheaper setting with cost by stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-event-cost-slo-desk/docs/main.webp)

## Try it

1. `GAMEPLAY_EVENTS` is selected. Press **Replay and tune**. The answer is 40 shards, a merge every 2 minutes on XSMALL and a quarter of the debug logs kept: 66.4% cheaper per million events, with freshness p95 at 8.4 minutes against a 15-minute target.
2. Read **Why not one step cheaper?**: 32 shards drop events during the tournament, and merging every 5 minutes makes data late. Then press **Write roadmap note** to get a short paragraph for a planning document.
3. Pick `AD_REVENUE_EVENTS` and press **Ask the model first**. The page shows the model's proposal and the replay's verdict on it. If the replay rejects it, you get the reason and the search's own answer.
4. Pick `STORE_RECEIPTS` and press **Replay and tune**. The page says to leave it as it is.
5. Under **Try a bad proposal**, press **Size the stream for the daily average** to see it refused with the number of events it would drop.

## Screens

| Screen | What it does |
|---|---|
| Tune | Pick a pipeline, see its cost and events per hour, then compare now with proposed, read the rollout changes, **Approve (simulated)** or **Reject**, and try a wrong change |
| Eval | Runs the three pipelines and four bad proposals against expected outcomes |

## How the AI is kept honest

- **The replay decides, not the model.** A proposal is parsed, checked for valid values and replayed over the day. The limit: the replay is a simplified model of cost and delay.
- **A roadmap note is kept when its numbers match the replay.** Otherwise a template note is shown with the rejected draft. The check covers numbers, not the wording around them.
- **The peak is in the test.** A day of traffic includes a tournament from 18:00 to 21:00 UTC, so a stream sized for the average shows its losses. A bigger or longer event than this one is not tested.
- **Revenue pipelines are not sampled.** The guard refuses a proposal that drops part of them. It relies on the pipeline being marked that way.
- **The search answers without a model.** With no model configured, replay, search and template notes still work, and the model button has nothing to add.

![Why the pick stops where it does, and the rollout plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-event-cost-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> T[Search tuner.py]
  A --> N[Notes narrate.py]
  T --> R[Replay and guard replay.py]
  T -->|optional proposal| M[Model gateway llm.py]
  N -->|optional draft| M
  P[Invented traffic pipelines.py] --> R
```

## Stack

| Part | Choice |
|---|---|
| Language | Python |
| Web | FastAPI, served by Uvicorn |
| Page | One static HTML file with plain scripting |
| Model | Optional, over a chat completions gateway |
| State | In memory |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/game-event-cost-slo-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gamecost.api:app --port 8080
```

Then open http://localhost:8080. In a second terminal, `pytest -q` runs the tests and `./run.sh eval` runs the gate. Set `LLM_GATEWAY_URL` to turn on the model.

## Technical details

- **Replay:** per hour. A provisioned shard takes 1,000 records a second and traffic bursts 1.3 times the hourly mean, so events above that rate are dropped. On-demand streams are billed per stream-hour and per GB.
- **Freshness:** buffer time, one minute of Snowpipe, the longer of merge interval and merge runtime, then the runtime. The p95 is weighted by delivered events.
- **Keep rule:** valid values, then completeness, then freshness p95, then at least 5% cheaper than today.
- **Search:** tries shard counts, buffer times, merge intervals, warehouse sizes and debug sampling rates. Among passing settings within 1% of the cheapest it takes the freshest.
- **Not modelled:** enhanced fan-out, stream consumers, Snowpipe Streaming, warehouse queueing and multi-cluster scaling.
- **Data and limits:** no personal data. Approving changes nothing outside the app, and a restart clears the audit list.
- **API:** `GET /health`, `/api/pipelines`, `/api/prices`, `/api/audit`, `/api/eval`; `POST /api/tune`, `/api/decide`, `/api/note`.
