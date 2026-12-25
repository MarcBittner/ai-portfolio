# Shift Dispatch Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shift-dispatch-fill-rate-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A marketplace for hourly work must find, for each shift, a worker who says yes and then
turns up. This app simulates one day, lets you change how offers are sent, and only puts a
change live if it passes a review.

**Live demo: [shift-dispatch-fill-rate-lab-demo.tanglement.dev](https://shift-dispatch-fill-rate-lab-demo.tanglement.dev)**

All workers and shifts are invented.

![Experiment result compared with the baseline, and the review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-dispatch-fill-rate-lab/docs/main.webp)

## Try it

1. Press **Run experiment** with the starting values. The fill rate is 72.3%, against 64.2% for offering each shift to the six nearest free workers with the skill at once.
2. Read **Technical review**. The four checks pass and it says the change is ready to ship.
3. Press **Promote to production**. The live configuration changes and the decision is logged.
4. Set the slider **Offer cap per worker per day** to 12 and **Workers offered per wave** to 8, then press **Run experiment**. Press **Promote to production**: it is rejected and the log names the failed checks.

## What it does

| Part | What it does |
|---|---|
| Tune the dispatch algorithm | Sliders for wave size, waves, reliability weight, offer cap and market seed |
| Result | Fill rate, no-shows and offers, next to the baseline |
| Technical review | Four pass or fail checks on the experiment |
| Production configuration and decision log | The live settings and the latest promote and reject decisions |

![A rejected change with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-dispatch-fill-rate-lab/docs/after.webp)

## Why it is built this way

- **Offers go out in small waves.** With the starting values, workers are ranked by a mix of their chance of saying yes and their reliability, and more shifts are covered with fewer offers. The limit: with the reliability weight at 0, they are ranked by distance.
- **Each offer adds to a worker's fatigue in the model.** So the cap on offers matters. The limit: the fatigue rule is an assumption of the model.
- **The server rejects a change that fails review.** A higher fill rate can still send one worker too many offers. The limit: the four checks are fixed in the code, and no sign-in controls who promotes.
- **Both methods face the same market.** A worker's random draw depends on the seed, shift and worker. The limit: acceptance chances still differ with the offers each has had.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[Node HTTP server]
  A --> M[Market generator]
  M --> D[Dispatch simulation]
  D --> R[Review checks]
  R --> S[(In-memory experiments, decisions, live settings)]
```

## Stack

| Part | Used |
|---|---|
| Server | Node 22 with ES modules, no runtime dependencies |
| Page | JavaScript served from the server |
| Data | In memory |
| Tests | Node test runner |

## Run it

You need Node 22 or newer.

```sh
cd projects/shift-dispatch-fill-rate-lab
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Model:** 400 workers and 260 shifts in one day, built from the seed.
- **Lift check:** it averages fill rate over 8 fixed seeds, 1 to 8, which can include the seed you chose.
- **Privacy:** experiments and decisions are shared by all visitors and reset on restart.
- **API:** `GET /api/state`, `POST /api/experiments`, `POST /api/promote`, `GET /health`.
- **Tests:** repeatable runs, the offer cap, the baseline comparison, the review and the API.
- **Not included:** a database, a mobile app and real worker data.
