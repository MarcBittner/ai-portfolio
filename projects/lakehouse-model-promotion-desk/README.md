# Lakehouse Model Promotion Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lakehouse-model-promotion-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A parcel carrier can phone one customer in five to warn that a parcel may be late, and a model picks
whom to phone. Then a new hub opens and the model starts missing late parcels. This desk shows what
changed, trains a replacement, and lets it go live only after it passes four tests.

**Live demo: [lakehouse-model-promotion-desk-demo.tanglement.dev](https://lakehouse-model-promotion-desk-demo.tanglement.dev)**

The carrier, its parcels and its regions are invented.

![Week 14, with the live result down and two inputs marked as drifted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-model-promotion-desk/docs/main.webp)

## Try it

Visitors share one registry, so press **Reset** first.

1. Press **Load next week** four times, to week 14. **Live model result** falls from 49% to 34%, and **Drift since training** marks **Run distance** and **Share from the new hub** as drifted.
2. Choose **Last 4 weeks, plus the delivery scan delay**. Press **Train challenger**, then **Run release gates**. It finds 54% of the late parcels and is still blocked, because the scan delay is only known once the van is on the road.
3. Choose **Original weeks 2 to 8, refitted**, train and run the gates again. It fails two gates: old weeks teach it nothing about the new hub.
4. Choose **Last 4 weeks, with hub features**, train and run the gates. The four gates pass, and **Note for the client** recommends the release.
5. Press **Promote to champion**. The live result rises to 46%. **Roll back** puts the first version back.

## What it does

| Part | What it does |
|---|---|
| Live model result | Share of late parcels found by this week's calls, with a bar per week |
| Drift since training | Compares four inputs with the training weeks and marks them stable, watch or drifted |
| Model registry | Lists each version with its recipe, weeks and run, and who is champion or challenger |
| Release gates | Tests the challenger against the live model on the latest week |
| Note for the client | A short text in plain words with the result and a recommendation, written by fixed rules |
| Change log | The latest trainings, gate results, promotions and rollbacks |

## How the AI is kept honest

- **A new model goes live only after four gates pass.** The server refuses a promotion when a gate failed or when the gates ran in an earlier week. Limit: the pass marks are fixed numbers in `desk.py`, and a rollback does not run the gates.
- **Inputs recorded on the road are refused.** A gate compares the model's columns with the list `KNOWN_AT_DISPATCH`. It stops the best-looking model in the demo. Limit: a person keeps that list, and the gate trusts it.
- **The test week is held back from training.** A challenger learns from earlier weeks and is judged on the latest one. Limit: it is one week of 700 parcels, and you may try again on the same week as often as you like.
- **The score counts what dispatchers can act on.** It is the share of all late parcels that fall in the riskiest 20%, not a general accuracy figure. Limit: if the carrier could make more or fewer calls, `CALL_SHARE` must change and the models must be judged again.
- **Undoing a release is one step.** Going live moves the `champion` label, and the old version stays registered. Limit: it goes back one release, not further.

![Four release gates for the model with the scan delay, one of them failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-model-promotion-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[data.py: invented parcels] --> L[(SQLite: parcels)]
  L --> F[SQL view: order_features] --> T[Train with scikit-learn]
  T --> R[(MLflow registry in SQLite)]
  A --> G[Release gates] --> R
  F --> G
  R --> P[champion label] --> S[Live result and drift] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | SQLite and a SQL view with a trailing four-week late rate per region |
| Model | scikit-learn: `StandardScaler` and `LogisticRegression` |
| Registry | MLflow tracking and model registry, in a local SQLite file |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository. The first start trains the first release.

```bash
cd projects/lakehouse-model-promotion-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn --factory promodesk.app:create_app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in and no personal data. Visitors share one registry.
- **Storage:** files go to the folder named in `STATE_DIR`, or `state`. The Docker image starts from a fresh copy at each start.
- **Drift:** the population stability index (PSI) of the current week against weeks 2 to 8. Above 0.25 counts as drifted.
- **Data:** 700 parcels a week for 18 weeks, from a fixed seed. The new hub opens in week 11.
- **Limits:** in week 11 even the recipe with hub features fails, because it has not seen the hub yet.
- **Tests:** drift, the three recipes, promotion, rollback and reset.
- **Not included:** a hosted lakehouse, scheduled jobs and a model serving endpoint.
