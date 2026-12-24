# Member risk release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-risk-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A health plan's machine learning team runs models that pick which members get a call or a
reminder. This desk shows the team's manager which models can go to production, which are
slipping, and what is blocking the team.

**Live demo: [member-risk-release-desk-demo.tanglement.dev](https://member-risk-release-desk-demo.tanglement.dev)**

All members and claims are invented.

![Models screen showing three member risk models that need action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-risk-release-desk/docs/board.webp)

## Try it

1. On **Models**, press **Reset sample data**. All three models read **Needs action**, and the **Team work** table lists why.
2. Press **Repeat emergency room use**. On **Monitor**, 2026-04 is below the accuracy floor, its emergency visit counts have drifted and its scores arrived late. In 2026-05 the members' ages have drifted.
3. Press **Retrain on May members**. Every gate reads **Pass**. Press **Sign as Business owner**, **Sign as Legal** and **Sign as Compliance**, then **Release 1.1**. On **Monitor**, 2026-05 now reads **Within limits**.
4. On **Release**, tick **Include the leaky feature** and press **Train candidate**. Accuracy jumps, but the first gate reads **Fail**. Press **Release 1.2** and it is refused.
5. Open **Dataset** to read the SQL and the leak check, then **Audit log** to see the refusal.

## Screens

| Screen | What it does |
| --- | --- |
| **Models** | Each model's version, accuracy against its floor, drift, scoring time and status, plus the team's open work |
| **Dataset** | The DuckDB query that builds the features, the first rows and the leak check |
| **Release** | Train a candidate, compare it with the serving model, clear the gates, sign off and release, with a one page memo for leaders |
| **Monitor** | Six months of service levels, with retrain, roll back and retire |
| **Audit log** | Who did what, including refused releases |

## Why it is built this way

- **A model that sees the future is stopped.** The features are rebuilt from claims dated before the scoring date only. Any column that changes used later claims, and the gate fails.
- **Accuracy alone does not ship a model.** It must also match the serving model, give calibrated probabilities, reach rural and Spanish speaking members about as often as others, and score 100,000 rows in time.
- **The author cannot approve their own work.** Release needs business, legal and compliance sign-offs, and the author can give neither a sign-off nor the release.
- **Leaders get the decision in plain words.** The memo states what the model does, how often it is right, where it is weakest and what it must not be used for.
- **The record is hard to rewrite quietly.** Each log entry carries a hash of the one before it.

![Release gates with a failed leak check and higher accuracy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-risk-release-desk/docs/gates.webp)

## Architecture

```mermaid
flowchart LR
  G[Invented members and claims] --> D[DuckDB feature SQL]
  D --> T[scikit-learn training]
  T --> R[Release gates]
  R --> S[Sign-offs and release]
  S --> M[Monthly service levels]
  M -->|retrain| T
  U[Browser] --> A[FastAPI] --> S
```

## Stack

| Layer | Choice |
| --- | --- |
| Web | FastAPI and one static page, no build step |
| Data | DuckDB, in memory |
| Models | scikit-learn logistic regression and gradient boosted trees |
| Container | Python 3.12 slim |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/member-risk-release-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn riskdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data.** A seeded generator makes 48,000 member records: 12,000 for training and 6,000 for each of six months, with about half a million claim rows. It plants a claim coding fault in 2026-04 and a newly enrolled, younger and more rural group in 2026-05.
- **Invented service record.** The times the monthly scoring job finished are fixed sample values. The gate that times scoring is measured live.
- **Models.** Held-out data is 30 percent of the population trained on. Drift is the population stability index per feature, with a limit of 0.20.
- **State.** Versions, sign-offs and the log sit in memory, are shared by all visitors and clear on restart or reset. There is no login; the name box stands in for one.
- **Limits.** No real health data, no scheduled jobs, no R code and no cluster computing. A model here must not be used to deny or limit care.
- **Tests.** pytest covers the floors, the leak check, the sign-off rules, the planted faults, retraining and the memo.
