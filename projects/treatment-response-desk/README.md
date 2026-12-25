# Treatment response desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://treatment-response-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

Clinicians treating severe mental illness need to know whether a patient is getting better,
who may need emergency care soon, and whether data from a wearable is worth trusting.
This desk works through each question on simulated patients.

**Live demo: [treatment-response-desk-demo.tanglement.dev](https://treatment-response-desk-demo.tanglement.dev)**

All patients are invented, and nothing here is medical advice.

![Response rates by diagnosis and the choice for missed visits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/treatment-response-desk/docs/main.webp)

## Try it

1. Under "Who is responding?" set **Missed visits** to **Count a missed visit as not responding**. The response rates change.
2. Press **Compare the two ways**. You see the plain difference, the adjusted one and the effect built into the simulation.
3. Read the table under "Add data sources one at a time". Wearables read "ships" and voice reads "held back".
4. Press **Show patients to review**, then a patient number. The record shows scores, sleep, steps and events.
5. Press **Simulate the update**. A wearable starts under-counting, an alarm appears, and a model without device data is compared.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Who is responding? | Response rates by diagnosis, with a choice of week, missed-visit rule and threshold |
| Does the medication augmentation help? | A plain and an adjusted comparison of an added medication |
| Add data sources one at a time | Tests wearables and voice, with calibration and results by diagnosis |
| This week's review list | Up to eight held-out patients by four-week risk, with reasons |
| Patient subgroups | Groups symptom courses into five clusters |
| Safe rollout: a wearable firmware update | Simulates a faulty update and measures device input drift |
| The data pipeline | Shows the SQL tables and the feature query |

## How the AI is kept honest

- **The response rule is written on screen.** Response is a sustained drop from the patient's own starting score: at the standard threshold, 50% on the MADRS scale and 30% on BPRS. The limit: missed visits can fall between the two readings, and a carried-forward score can count twice.
- **Wearables and voice ship only if the low end of their gain range is above 0.005.** The range resamples whole patients, because one patient's weeks are not independent. The limit: the same held-out patients choose the sources and report the scores.
- **The feature query reads that week and earlier.** A test removes later data and compares the results. The limit: the simulator builds sleep values from later severity, and the event label looks ahead.
- **The adjusted comparison is shown beside the true effect.** The simulation knows what each patient would have done without the medication. The limit: here the adjusted figure is 15.1 points against a true 9.9, and it cannot correct for what was not recorded.
- **A model without device data is kept ready.** The page shows its results after the faulty update. The limit: it does not switch by itself, and its alert share is held at 5% by resetting its cut on that data.

![The source table showing wearables shipped and voice held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/treatment-response-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[data.py: simulator] --> P[pipeline.py: SQLite features]
  D --> M[measure.py: response and adjustment]
  P --> T[model.py: risk, clusters, drift]
  M --> A[api.py: FastAPI]
  T --> A
  A --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one HTML page |
| Features | SQL on SQLite, in memory |
| Models | scikit-learn logistic regression and k-means, NumPy |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/treatment-response-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn trdesk.api:app --port 8080
```

Open port 8080 on your machine. When no trained file is there, the patients are generated and the models trained on first use, so the page takes longer.

## Technical details

- **Data:** 1800 simulated patients over 26 weeks, with a fixed random seed. The Docker image trains the models when it is built.
- **Privacy:** the page sends your choices of week, rule, threshold, diagnosis and patient number. The server may log them.
- **Comparison model:** gradient boosting is scored on the same inputs. The page keeps the logistic model, which is easier to read.
- **Not measurable:** under the observed-visits rule, a patient who missed the last two visits is left out of the response rate.
- **Tests:** they cover later-week leakage, the response rules, the source gate, the adjustment, the device change and the pages.
- **Not included:** real patients or devices, deep learning, validation of the rating scales and sign-in. Results describe the simulator.
