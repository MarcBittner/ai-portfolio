# Therapist matching desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://therapist-match-capacity-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

An online therapy service has many people waiting and few open therapist places. Who should
each person see? This app scores therapists for each new member, then fills the places for the
whole queue at once, so one person is less likely to take the only good fit for another.

**Live demo: [therapist-match-capacity-desk-demo.tanglement.dev](https://therapist-match-capacity-desk-demo.tanglement.dev)**

All therapists, members and past outcomes are invented. The percentages say nothing about real therapy.

![The member queue with assigned therapists](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapist-match-capacity-desk/docs/main.webp)

## Try it

1. Keep **Normal week** selected and press **Reset demo**. The cards show 40 members waiting, 40 open slots, and 33 matched against 32 for first come, first served.
2. Click the first row of the queue. You see how many therapists can serve that member, up to five of the highest scored, and what moved each score.
3. Set **Therapist capacity** to **Half the open slots**. 7 slots remain. The expected number who keep coming is 6, against 4.7 for first come.
4. Set it back to **Normal week** and press **Run 8 weeks**. The integer program row has the most members who kept coming.
5. Under **Model releases**, choose **Boosted trees + session count** and press **Train and gate**. It is rejected, although its AUC is 1.

## What it does

- **Queue.** Each member's needs, waiting time, assigned therapist and first come choice.
- **Member detail.** Up to five therapists, score changes by factor, and the retrieval SQL.
- **Eight weeks.** New members arrive and are matched three ways.
- **Model releases.** Trains a candidate and accepts or rejects it, with the reason.

## Why it is built this way

- **Licence and language come first.** SQL picks the therapists licensed in the member's state who speak their language, and only those are scored. The limit: concern, time and format only change the score.
- **The queue is assigned together.** An integer program gives each member at most one therapist and respects open places. Each placement is worth one point, plus the model score, plus a little for each day waited.
- **Training and serving share one feature function.** The past stay rate reads weeks before the holdout. The session count candidate adds its own extra column, and the gate rejects it.
- **A gate decides releases.** A candidate is rejected if it declares an input unknown at match time, or does not beat the live model on held-out weeks. The limit: an undeclared leak is not detected.
- **Calibration is checked for trained models.** Hand-written rules are exempt, and they were the first model.

![A rejected model in the release table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapist-match-capacity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> Q[SQL retrieval in SQLite]
  Q --> S[Model scores]
  S --> O[Integer program]
  A --> R[Model registry and gate]
  R --> S
  A --> E[Eight week simulation]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Data | SQLite in memory |
| Models | scikit-learn: logistic regression, gradient boosting and a small neural network |
| Assignment | SciPy `milp` with NumPy |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/therapist-match-capacity-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn matching.api:app --port 8080 --app-dir src
```

Open http://127.0.0.1:8080.

## Technical details

- **Data.** A hidden stay probability generates past outcomes. The trained models learn from those outcomes and do not see the probability.
- **Simulation.** It runs 56 days. A member gives up after waiting more than 10, and a match holds a place for 28. Each policy gets the same arrivals and the same luck.
- **Shared state.** The demo has one release table for all visitors. **Reset demo** brings it back to the first two releases.
- **Tests.** They cover retrieval against the rule in Python, leakage into the history feature, a case where first come does worse, place limits, the simulation's counting and gate rejections.
- **Limits.** The shares on screen are estimates on invented data. The better assignment can still lose on a single measure.
- **Not included.** Sign-in, a database that survives restart, real health data, language models and drift monitoring.
