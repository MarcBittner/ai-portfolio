# Member risk release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-risk-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A health plan's machine learning team runs models that pick which members get a call or a
reminder. This desk shows the team's manager which candidate models pass their checks, which
serving models are slipping, and what is blocking the team.

**Live demo: [member-risk-release-desk-demo.tanglement.dev](https://member-risk-release-desk-demo.tanglement.dev)**

All members and claims are invented.

![Models screen showing three member risk models that need action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-risk-release-desk/docs/main.webp)

## Try it

1. On **Models**, press **Reset sample data**. The three models read Needs action, and the team work table lists why.
2. Press **Repeat emergency room use**. On **Monitor**, 2026-04 is below the accuracy floor, the past year's emergency visit count has drifted and its scores arrived late. In 2026-05 the members' ages have drifted.
3. Press **Retrain on May members**. The gates read Pass. Sign as business owner, legal and compliance with the three buttons, then release 1.1. On **Monitor**, 2026-05 now reads Within limits.
4. On **Release**, tick **Include the leaky feature** and press **Train candidate**. Accuracy jumps, but the first gate reads Fail. Press the release button for 1.2 and it is refused.
5. Open **Dataset** to read the SQL and the leak check, then **Audit log** to see the refusal.

## What it does

| Part | What it does |
| --- | --- |
| Models | Each model's version, accuracy against its floor, drift, scoring time and status, plus open team work |
| Dataset | The DuckDB query that builds the features, the first rows and the leak check |
| Release | Train a candidate, compare it with the serving model, read the gates, sign, release and download a short memo |
| Monitor | Six months of service levels, with retrain, roll back and retire |
| Audit log | A hashed list of what was done to the models |

## Why it is built this way

- **A claim column that uses later claims fails a gate.** The features are built again from claims dated before the scoring date, and a column that changes is named. The check covers claim columns, not other sources of leakage.
- **Accuracy alone does not release a model.** When trained, it must reach its accuracy floor, score no more than 0.005 below the model then serving, stay within a calibration error of 0.04, keep the recall gap between urban and rural and between English and Spanish speaking members at 0.12 or less, and score 100,000 rows within 2 seconds. Measured values are rounded to three places first.
- **The author's name is refused for sign-off and release.** Release needs business, legal and compliance sign-offs. The page trains as "Model author". Names are not checked, so one other name can give all three.
- **The log entries are chained.** Each entry carries a short hash over the one before it and itself. The app does not check the chain.

![Release gates with a failed leak check and higher accuracy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-risk-release-desk/docs/after.webp)

A memo on the Release screen says what the model does, how often the contacted members go on to
have the outcome, which group it reaches least, and that it must not be used to deny or limit care.

## Architecture

```mermaid
flowchart LR
  U[Browser] --> A[FastAPI]
  A --> K[Desk state]
  G[Invented members and claims] --> D[DuckDB feature SQL]
  D --> T[scikit-learn training]
  T --> R[Release gates]
  R --> K
  K --> M[Monthly service levels]
```

## Stack

| Layer | Choice |
| --- | --- |
| Web | FastAPI and one static page |
| Data | DuckDB, in memory |
| Models | scikit-learn logistic regression and gradient boosted trees |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/member-risk-release-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn riskdesk.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Data:** a seeded generator makes 48,000 member records, 12,000 for training and 6,000 for each of six months, with about half a million claim rows. It plants a claim coding fault in 2026-04 and a younger, more rural group in 2026-05.
- **Service record:** the times the monthly scoring job finished are fixed sample values. The scoring speed gate is measured live, so its result depends on the machine.
- **Models:** 30 percent of the data a candidate is trained on is held out. Drift is the population stability index per feature. The largest one in a month is flagged when it reaches 0.20.
- **State:** versions, sign-offs and the log are in memory, shared by all visitors and cleared on restart or reset. There is no sign in, and roll back and retire need no sign-off.
- **Limits:** no real health data and no scheduled jobs. A model here must not be used to deny or limit care.
- **Tests:** the floors, the leak check, the sign-off rules, the planted faults, retraining, the memo and the log.
