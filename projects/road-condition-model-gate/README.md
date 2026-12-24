# Road Condition Model Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://road-condition-model-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A county wants a model to pick which road sections its repair crews inspect. A wrong pick costs a crew
visit, and a missed one leaves a failing road. This demo agrees on targets first, tests the models
against them, and says release or hold. It then checks the model again on the next survey.

**Live demo: [road-condition-model-gate-demo.tanglement.dev](https://road-condition-model-gate-demo.tanglement.dev)**

The roads, survey records and faults are invented.

![Release test with three methods, four targets and a Release verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/road-condition-model-gate/docs/main.webp)

## Try it

1. Press **Load survey batch**. It accepts 3,990 of 4,003 records and sets 13 aside, each with a reason.
2. Press **Train and test models**. The verdict is release: gradient boosted trees meet the four targets. The county's current rule misses two of them.
3. Press **Score next survey**. The model stays healthy. Then set **What changed in the field** to **West district switched to a new survey camera** and press it again. The verdict turns to hold, and the page tells you to stop using scores in West.
4. Press **Write county brief** for the result in plain words.
5. Set **Crew capacity (sections)** to 100 and press **Train and test models** again. The verdict is now hold, because no model meets the four targets.

## What it does

| Part | What it does |
|---|---|
| Survey intake | Checks each record for faults and splits the rest into training, tuning and test sections |
| Success targets | Four targets you can change, and a table of what each method reached |
| Next survey cycle | Scores a new survey, maps hits and misses, and looks for changed measurements |
| Explain it to the county engineer | A brief with the verdict, the missed sections and next steps |

## How the AI is kept honest

- **The targets come before the model.** A model is released only when it meets the four targets on sections it was not trained on. Limit: you can change the targets and test again on the same sections, and a lucky pass gets more likely with each try.
- **The cut-off is not set on the test sections.** It is chosen on separate tuning sections, two points above the target for faults caught. Limit: two points are not always enough. With the target lowered to 80%, boosted trees caught 72.7% on the test, and no model was released.
- **The weakest district counts, not only the average.** A model that fails one district is held, even with a good total. Limit: the test holds 49 to 67 failing sections per district, so a few roads move its share.
- **Changed measurements raise an alarm.** Monitoring compares cracks, ruts and roughness by district with the training data. After the camera change, the share of failing sections caught in West fell to 18.2%, and the page said hold. Limit: that share needs sections checked in the field, and the demo knows those results from the start.
- **The current rule takes the same test.** The county's roughness rule gets its own cut-off and faces the same targets, so you can see what the model adds. Limit: the data is invented, so the gain says nothing about real roads.

![Hold verdict after the camera change, with missed sections in West on the map](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/road-condition-model-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Survey batch] --> I{Record checks}
  I -->|fault| X[Set aside with reason]
  I -->|ok| T[Train and tune models]
  T --> G{Four targets on test sections}
  G -->|met| R[Release]
  G -->|not met| H[Hold]
  R --> M[Next survey: recall and drift]
  M --> H
  R --> B[County brief]
  H --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Models | Logistic regression and gradient boosted trees from scikit-learn |
| Data | pandas and NumPy, made in memory from fixed seeds |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/road-condition-model-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn roadgate.app:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. The server keeps nothing about a visitor; the targets travel with each request.
- **Split:** half of the accepted records train the models, a fifth sets the cut-off, and the rest is the test.
- **Drift:** the page uses the population stability index and raises an alarm above 0.2.
- **Brief:** a fixed template filled with the measured numbers. The project uses no language model.
- **Tests:** each planted fault, the default release, targets out of reach, the camera change in West, and the cut-off.
- **Not included:** road photos, real survey files, retraining, and sign-in.
