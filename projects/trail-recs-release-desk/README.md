# Releasing a new trail recommender when snow arrives

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trail-recs-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

A hiking app suggests trails to its members. Its model learned in autumn, so when snow comes it
keeps sending people to trails they cannot use. This app shows that week, lets you release a
better model or take it back, and shows what the work pushes out of the team's plan.

**Live demo: [trail-recs-release-desk-demo.tanglement.dev](https://trail-recs-release-desk-demo.tanglement.dev)**

All trails, members, people and figures are invented.

![The hit rate falling and the snowed-in trails members are shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trail-recs-release-desk/docs/main.webp)

## Try it

1. Press **Reset data**, then **Load next week**. The hit rate falls, the input drift turns red and many suggested trails read "Snowed in".
2. Set **Training data** to **Autumn weeks only**, press **Train candidate**, then **Evaluate**. The candidate is blocked as no better than the live model.
3. Set **Training data** to **Only weeks since the season changed**, train and evaluate again. It passes. Press **Promote** and the trails on screen change. **Roll back** restores the old model.
4. Press **Load next week**. A week in kilometres fails a data test and is held. Press **Convert km to miles and load**.
5. Press **Reset data**, **Load next week**, then **Team plan**. The snow fix is on top. Press the arrow beside **Similar-trails ranking** four times and watch which request slips.

## Screens

| Screen | What it does |
|---|---|
| Model health | Hit rate, drift, the release controls, suggested trails, weekly history and the log |
| Team plan | Requests in priority order, who takes each, and a stakeholder update |

The data is one shared set, so other visitors' presses change it too.

## Why it is built this way

- **A candidate is judged on rows it never trained on.** These are the latest week of half the members, though their earlier weeks may be in training.
- **A model must win overall without losing a group.** When scored, it has to beat the model then live on all held-back members and lose no more than one point on new members or members with a dog. Other groups are not checked, and a rollback does not clear an earlier pass.
- **A week that fails a data test is held.** It stays out of monitoring and training until converted. A fault no test looks for gets through.
- **The previous model is kept.** **Roll back** returns to it without retraining, one step only.
- **The update is written from the screen's numbers.** It takes the hit rate, live model, holds and plan from the same state. It does not judge whether they are right.

![A candidate passing the release gate by member group](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trail-recs-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Seeded weekly events] --> D[dbt build and tests in DuckDB]
  D --> M[Ranker: train, monitor, gate]
  M --> A[FastAPI]
  T[Team plan] --> A
  A --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Data | dbt Core on DuckDB |
| Model | Logistic regression written with NumPy |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn trailrecs.app:app --port 8080
```

## Technical details

- **Model:** a logistic regression on five features: distance gap, climb gap, high point, height above the snow line and a blocked dog.
- **Measures:** the hit rate is the share of each member's top two suggestions that they hiked. Drift is a population stability index against autumn, with a limit of 0.2.
- **Data tests:** dbt builds a staging table, trail and member tables and a fact table, with 9 tests.
- **Plan:** incidents go first, then requests in your order, each to someone with the skill and enough days. With no privacy review pending, a request nobody has room for slips. A request that uses member location waits for a privacy review.
- **State:** held by the running app and reset on restart.
- **Not included:** a cloud warehouse, a scheduler, streaming input or sign-in.
