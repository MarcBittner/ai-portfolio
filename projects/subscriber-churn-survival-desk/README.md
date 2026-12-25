# Subscriber churn and survival desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://subscriber-churn-survival-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A weekly box subscription loses customers who start skipping and then cancel. This desk
ranks who is likely to leave, guesses why, estimates who an offer would keep and watches
whether the model still fits.

**Live demo: [subscriber-churn-survival-desk-demo.tanglement.dev](https://subscriber-churn-survival-desk-demo.tanglement.dev)**

The customers and their outcomes are invented.

![The survival curve, the lifecycle moves and the most at-risk subscribers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subscriber-churn-survival-desk/docs/main.webp)

## Try it

1. Press **Reset to the launch model**, then reload the page. The top shows a survival curve of 8,000 subscribers and their moves between states.
2. Press **Show the 10 most at-risk subscribers**, then choose a row. You see the likely reason, the estimated effect of an offer and an 8 week curve.
3. Press **Run the incrementality check**. Offering everyone loses money. Offering the 30% with the highest modelled uplift makes a small gain.
4. Press **A new delivery carrier starts**. The status raises an alert on late deliveries and calibration.
5. Press **Retrain and gate**. A new model is trained and the registry records whether it replaced the old one.

The demo is shared, so another visitor's clicks can change what you see.

## What it does

| Part | What it does |
|---|---|
| Where customers are heading | Survival curve and week to week lifecycle moves |
| Who is at risk | Risk over 4 weeks, likely reason, offer estimate and a suggested action |
| Who is worth an offer | Compares three ways of choosing who gets an offer |
| Is the model still right | Feature drift, calibration, retraining and a registry |

## Why it is built this way

- **Risk is not the same as worth acting on.** An offer goes only to customers whose modelled gain is above its cost. The limit: the gain is an estimate for a group like them, not a measurement of one person.
- **The offer is judged against a random half.** Offers went to a random half in week 8, and held-out customers in both halves are compared. The limit: the groups are small and the data was made to have these effects.
- **Offers follow the likely reason.** A classifier chooses price, variety, delivery or life change. For customers worth an offer, each reason has its own action. The limit: it learned from invented exit reasons.
- **A new model must pass a gate.** It needs a lower Brier score on the same held-out customers, compared to four decimals, and an AUC no more than about 0.01 worse. The limit: passing means better than the old one, not good. The launch model's AUC was about 0.64.

![The drift alert and the registry after retraining](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subscriber-churn-survival-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded weekly panel] --> T[Train models]
  T --> S[Desk service]
  G --> S
  B[Browser page] --> A[FastAPI] --> S
  S --> D[Drift and calibration]
  D --> R[Retrain and gate] --> T
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Models | scikit-learn and NumPy |
| Screen | One static HTML page |
| Data | NumPy arrays in memory, built from fixed seeds |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/uvicorn churndesk.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Models:** logistic regression for churn risk, weekly hazard and reason; a two model uplift estimate with gradient boosting; a four state lifecycle chain; a Kaplan-Meier curve.
- **At-risk list:** it can include customers who cancelled in the week it reads.
- **Drift:** population stability index on five features. The calibration check compares predicted and actual churn.
- **Start up:** the models are trained when the server starts, so the first request can wait.
- **State:** shared by visitors and lost on restart.
- **Privacy:** there is no sign-in and the data is invented.
- **Not included:** a language model, real customer data and sending offers.
