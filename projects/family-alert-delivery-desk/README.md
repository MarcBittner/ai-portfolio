# School alert delivery desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://family-alert-delivery-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A school closes early and families must hear within five minutes. This app shows which families a
simulated alert misses, why, and the smallest change that fixes it.

**Live demo: [family-alert-delivery-desk.demo.tanglement.ai](https://family-alert-delivery-desk.demo.tanglement.ai)**

The district, families and figures are invented. No messages are sent.

![An early dismissal alert stuck behind a newsletter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-alert-delivery-desk/docs/main.webp)

## Try it

1. The page opens on an early dismissal sent behind a newsletter. The tile "Reached within 5 minutes" reads 0%.
2. Press **Try the recommended fix**. A separate lane for urgent alerts lifts it to 99.5%, and "The tradeoff" shows the other mail finishing later.
3. Press **The text carrier slows to a crawl** and tick **Double the dispatch workers**. The result barely moves. The recommended fix, a second carrier, meets the target.
4. Press **App notifications stop arriving**, then click a family to see each attempt. Apply the fix and watch the never reached count fall.
5. Press **Draft the superintendent update**, **Ask the model for a plan**, and **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Pick what goes wrong | Five situations, from an ordinary day to two faults at once |
| What families experience | Share reached in time, late and missed families, an error budget and two charts |
| Fix it | Four changes to tick, a recommendation, approval, and a model plan or summary |
| Delivery status per family | Search and filter families and read the attempts, 40 rows at most |
| Does the recommendation hold up? | Shows how the five cases came out on five family lists |

## How the AI is kept honest

- **The simulation judges the model's plan.** A reply must give a list of known change names, then the simulation marks it accepted, rejected or more than needed. The model's reason text is not checked, and a badly shaped reply can fail the request.
- **The model's update gets a number check.** When the check finds a number that the code's own draft does not have, that draft is shown instead. It is a simple check: numbers spelled as words pass, and so does a real figure used wrongly.
- **Approval checks the plan first.** A plan that misses the target is refused. One that is bigger than needed is allowed, and approving is one button with a simulated effect.
- **The recommendation needs no model.** Code simulates the 16 combinations of four changes and picks a smallest one that meets the target. It measures this simulation, not real traffic.

![The app outage case with the model plan and the code check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/family-alert-delivery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Alert simulation]
  A --> P[Planner]
  P --> S
  A -. optional .-> M[Model server]
  M --> C[Code checks]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline SVG charts |
| Model | Optional server with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without a model the recommendation and the written update still work.

```bash
cd projects/family-alert-delivery-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8047
```

## Technical details

- **Simulation:** 3,000 seeded families, one step each 10 seconds for 30 minutes. A dispatcher feeds app, text, email and voice queues at fixed rates. When the next job's lane in its channel queue holds 4,000, the dispatcher stops taking from that line.
- **Retries:** without fallback a failed send is tried up to twice more on the same channel. With fallback on it can move to another channel the family allowed.
- **Target:** 99% of reachable families within five minutes. The budget assumes twelve alerts a month. Families with no working contact are counted as needing an office call.
- **Model limits:** ten requests a minute per forwarded address. The counters are cleared once more than 2,000 addresses are tracked. The request carries no key and no model name.
- **Privacy:** the model gets the simulated facts and a visitor address. The approval log is kept in memory and shared by all visitors. Approving shows its last five entries.
- **Recommendation:** fewest changes first, then fewest texts through the second carrier.
- **Eval:** the expected fix for each case is written from the fault injected. It checks that the fix is found, meets the target and sends on no channel a family did not allow. Running the eval command rewrites `eval-report.md`, and the container computes the table when it is built.
