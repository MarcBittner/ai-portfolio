# Instant loan decisions: fresh enough, fast enough?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-scoring-ops-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A team runs the model that approves small loans while the applicant waits. If payment
data arrives late, it approves people it should decline. This app replays an hour of
applications, shows what went wrong, and shows what the team can still commit to.

**Live demo: [loan-scoring-ops-desk.demo.tanglement.ai](https://loan-scoring-ops-desk.demo.tanglement.ai)**

The borrowers, events, models and engineers are invented.

![The desk with a late event stream and wrong decisions marked red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-scoring-ops-desk/docs/main.webp)

## Try it

1. Look at the first screen. **What is happening** is set to **Event stream falls behind**. **Wrong decisions** is red at 9.6%, and a table lists decisions the lag changed.
2. Tick **Hold decisions on stale features** and press **Replay the hour**. Wrong decisions drop to 0%, and all 900 applications are held for manual review.
3. Untick it, pick **Partner launch, 4x traffic** and press **Replay the hour**. **Slowest 1% of decisions** shows over 5 s. Set **Scoring replicas** to 6 and replay: it falls under 300 ms.
4. Set **Scoring replicas** back to 2 and press **Run release gate** with **Share of traffic for v4** at 10, then at 100. Both say **Do not promote**.
5. Scroll to the quarter plan. Follow-ups for the incidents you replayed are committed, and some other items read **deferred**.

## What it does

| Part of the page | What it shows |
|---|---|
| Live scoring | Stale features, wrong decisions and held applications for one replayed hour, with speed from a queue simulation |
| Decisions the lag changed | The first 8 applicants whose decision differs from the one with fresh data |
| By market | Applications, approval share, wrong and held, by country |
| Model release gate | A new model against the current one, four checks |
| Team quarter plan | What a team of five can commit to in thirteen weeks |

## Why it is built this way

- **One function builds live and fresh features.** The app scores each applicant twice, once with the late stream and once with the events in full. The limit: "wrong" means differing from the fresh-data answer of the same model, not that a loan went unpaid.
- **The guard holds every application when the replayed lag is over 5 minutes.** It does not guess who has a missing event, so all go to manual review. The limit: it reads the scenario's lag setting. It does not measure the age of the data.
- **The release gate needs four passes.** Risk ranking (AUC), default rate among approved, score shift and latency must each pass. The limit: the thresholds are fixed in the code, and here v4 fails ranking by a small margin.
- **Incident work takes room from the plan.** Each replayed incident adds its follow-up at the top, and capacity stays the same. The limit: it is a simple fill in priority order, with fixed week estimates.

![The release gate turning down the v4 model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-scoring-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Replay one hour]
  A --> G[Release gate]
  A --> Q[Quarter plan]
  D[Invented borrowers and events] --> F[Feature windows]
  F --> M[Two scikit-learn models]
  M --> R
  M --> G
  S[Queue simulation] --> R
  S --> G
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Models | scikit-learn gradient boosting and random forest, NumPy |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn loanops.app:app --port 8080    # http://127.0.0.1:8080
```

The two models are trained when the app starts, on 5,000 invented borrowers. The REST
routes are listed at `/docs`.

## Technical details

- **Features:** three are counted or summed from recent events held in memory, and three come from the borrower record.
- **Latency:** it comes from a first-in, first-out queue simulation with an assumed model time of 38 ms for v3 and 125 ms for v4, plus 22 ms for features. It does not measure this server.
- **Gate limits:** AUC may trail by 0.002, the default rate may rise 0.5 points, the score shift must stay under 0.2, and the slowest 1% must be at or under 300 ms.
- **Scale:** 900 applications in the replayed hour and 3,000 borrowers for the gate. The speed simulation runs on its own, at a base rate of 18 requests a second.
- **Privacy:** no sign-in and nothing is saved. Reloading the page starts the plan again.
- **Tests:** they cover the lag, the guard, both latency fixes, the gate and the plan.
- **Not included:** a real message broker or feature store.
