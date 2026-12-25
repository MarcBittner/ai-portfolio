# Freight price adjustment gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://freight-price-adjustment-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A freight company wants to raise or cut prices without losing money on the guess. This app
checks a proposed change against fixed limits, tries it on part of a simulated stream of quotes,
and refuses approval unless the measured profit is higher.

**Live demo: [freight-price-adjustment-gate-demo.tanglement.ai](https://freight-price-adjustment-gate-demo.tanglement.ai)**

The lanes, quotes, rates and win odds are invented. Changes marked "AI proposal" are written by hand; the app calls no model.

![Price changes with their check results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/freight-price-adjustment-gate/docs/main.webp)

## Try it

The results below are from a freshly started server. Visitors share the experiments, so a public copy may already hold quotes.

1. Read the table on "Raise every lane by 15%" and on "Cut every lane by 10%". Each has a **FAIL** row and its button is off.
2. Press **Run 600 events** on "Raise Chicago to Dallas by 5%". Press it twice more. The verdict turns to "keep". Press **Approve** and a row appears under **Decisions**.
3. Press **Run 600 events** twice on "Raise Minneapolis to Kansas City by 9%". It passed the checks, but the verdict is "inconclusive". Press **Approve** and it is refused with the reason.
4. Read the stage times, counters and last events under **3. Pipeline observability**.

## What it does

| Part | What it does |
|---|---|
| Cost model | Least squares fit on 600 invented past lanes; a quote starts at its predicted cost times 1.10 |
| Pick an adjustment | Seven price changes, each with its check results |
| Live experiment | Win rate and profit per quote for the old and new price, with a verdict |
| Pipeline observability | Stage times, counters and recent events; times and counters are also at `/metrics` |
| Decisions | Approvals and rejections |

## Why it is built this way

- **Limits are checked before a change runs.** A move over 12%, an average margin under 5%, a peak-season cut over 3% or fewer than 40 matching sample quotes blocks it. The margin test is an average, so single quotes can fall below it. The peak rule applies only to changes aimed at peak quotes.
- **A floor lifts low prices.** In the run, a price under the 5% margin floor is raised to it. It uses the simulated true cost of the quote, which a real desk would not know so exactly.
- **Part of the traffic is held back from the change.** A hash of the change and quote number puts about half of the quotes in each group, so the price with and without the change can be compared over the same stream.
- **Approval needs a measured gain.** The server refuses it unless each group has 60 touched quotes and the score z reaches 1.64. The score is tested again after each run, which makes a lucky "keep" more likely. Rejecting is allowed at any verdict.

![The experiment table with its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/freight-price-adjustment-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> G[guardrails.py]
  G -->|pass| P[pipeline.py: price, adjust, floor, book]
  M[model.py: cost fit] --> P
  P --> E[experiment.py: two groups, verdict]
  P --> O[stage timings and metrics]
  E --> D[decision log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Cost model | Own least squares code, standard library |
| Page | One HTML file with inline script |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/freight-price-adjustment-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
./run.sh test
./run.sh serve
```

The app is then on port 8061. Set `PORT` to change it.

## Technical details

- **Model inputs:** miles, weight, fuel index and a peak-season flag.
- **Win odds:** a fixed curve in price over an invented market rate. A verdict describes that curve, not any real market.
- **Runs:** the page sends 600 events at a time; the API accepts a whole number and clamps it to 20 to 1,000.
- **Times:** the p95 shown is a histogram bucket edge, not an exact time, and it tops out at 5,000 µs.
- **Privacy:** no personal data. The experiments and decision log are shared by all visitors and cleared on restart.
- **Limits:** approving changes no price, and the same change can be approved again. There is no login.
- **Tests:** cover the cost fit, the move, margin and peak limits, the group split, approval and the metrics.
- **Not included:** a real message queue, a database or live market data.
