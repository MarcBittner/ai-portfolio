# Game event cost and SLO desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://game-event-cost-slo-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A games company pays to move and store each event its games send: taps, ad views, purchases.
This app looks for cheaper pipeline settings and turns down a saving that would lose too many
events or make dashboards too late.

**Live demo: [game-event-cost-slo-desk-demo.tanglement.dev](https://game-event-cost-slo-desk-demo.tanglement.dev)**

All traffic is invented, and the prices are illustrative list prices.

![A day of events with a tournament peak, and a cheaper setting with its cost by stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-event-cost-slo-desk/docs/main.webp)

## Try it

1. `GAMEPLAY_EVENTS` is already picked. Press **Replay and tune**. The pick is 40 shards, a merge every 2 minutes on XSMALL and a quarter of the debug logs kept. It is 66.4% cheaper, and freshness p95 is 8.4 minutes against a target of 15.
2. Read **Why not one step cheaper?**: 32 shards would drop events in the tournament, and a merge every 5 minutes would make data late.
3. Press **Write roadmap note** for a short paragraph to paste into a plan. Then press **Approve (simulated)** and find the line under **Audit**.
4. Pick `STORE_RECEIPTS` and press **Replay and tune**. The page says to leave it as it is.
5. Under **Try a bad proposal**, press **Size the stream for the daily average**. It is rejected, with the number of events it would drop.

## Screens

| Screen | What it does |
|---|---|
| Tune | Shows a pipeline's events per hour and current cost, searches for a cheaper setting and, when it picks one, compares the two, writes rollout steps and takes your decision |
| Eval | Runs the three pipelines through the search and four bad proposals through the guard |

## How the AI is kept honest

A model is optional. Without one, the search does the work.

- **A model's setting is used when it passes the replay.** Its times may be cut to whole numbers first. It must hold valid values, meet the completeness and freshness targets as rounded by the replay, and save at least 5%. A setting that fails leaves the search to answer. The limit: an accepted model setting is shown even if the search found a cheaper one, and the replay is a simplified model.
- **A roadmap note's digits are checked.** The note's digits are compared with a short list of the run's figures and 1, 2, 3, 24 and 95. A note that fails gives way to a template note. The limit: swapped figures, numbers as words, forms such as 3e2 and wrong wording can pass.
- **The tournament is part of the replayed day.** Traffic is higher from 18:00 to 21:00 UTC, so on `GAMEPLAY_EVENTS` a stream sized for the average shows its losses. A longer or bigger event is not tested.
- **Revenue pipelines refuse sampling.** A proposal that keeps only part of the debug logs is rejected on `AD_REVENUE_EVENTS` and `STORE_RECEIPTS`. This rests on how each pipeline is marked. On `GAMEPLAY_EVENTS`, sampled logs do not count as lost, even if none are kept.

![Why the pick stops where it does, and the rollout plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-event-cost-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Search]
  A --> N[Roadmap note]
  P[Invented traffic] --> T
  T --> R[Replay and guard]
  A --> R
  T -.optional proposal.-> M[Model gateway]
  N -.optional draft.-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with plain inline scripting |
| Model | Optional, through a chat completions gateway |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/game-event-cost-slo-desk
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn gamecost.api:app --port 8080
```

Then open http://localhost:8080. `./run.sh eval` runs the same checks as the Eval screen. Set `LLM_GATEWAY_URL` to turn on the model, then try **Ask the model first**.

## Technical details

- **Replay:** hour by hour. Each provisioned shard takes 1,000 records a second, and traffic is assumed to burst 1.3 times the hourly mean. Events over that rate are dropped. An on-demand stream drops none.
- **Freshness:** buffer time, one minute for Snowpipe, the longer of merge interval and merge run time, then the run time. The p95 is weighted by delivered events.
- **Search:** tries shard counts, buffer times, merge intervals and warehouse sizes, and debug sampling rates where the pipeline allows them. Among passing settings within 1% of the cheapest, it takes the freshest.
- **Rollout steps:** Terraform and Snowflake settings shown as text, a client setting when logs are sampled, and a watch step with checks. The app runs none of them.
- **Privacy:** the invented traffic holds no player records. With a model on, the pipeline's figures go to the gateway with the first address in the request's forwarding header, or else the caller's.
- **Limits:** state is in memory, so a restart clears runs and the audit list. The audit view shows the last 50 decisions. After 200 runs, new runs share one id, so an approval can reach a later run. Some odd numbers in a model reply end in an error.
- **Not modelled:** enhanced fan-out, stream consumers, Snowpipe Streaming and warehouse queueing.
