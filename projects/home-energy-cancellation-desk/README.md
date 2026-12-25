# Home energy cancellation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-energy-cancellation-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A company that sells home solar, batteries and heat pumps loses some customers between
signing and install. Three teams report three different cancellation rates. This app shows
one agreed rate, ranks which open projects to call, and tests whether the prediction model
is out of date.

**Live demo: [home-energy-cancellation-desk-demo.tanglement.dev](https://home-energy-cancellation-desk-demo.tanglement.dev)**

All data is invented.

![Three teams' cancellation rates beside the agreed one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-energy-cancellation-desk/docs/main.webp)

## Try it

1. Press **1. Shared numbers**. Finance says 22.7%, Consumer 20.7%, Operations 3.1% and the agreed definition 22.3%. Press **Show SQL** on a card to see what it counts.
2. Press **2. Who to call**. Change **Calls the team can make** to 30, and the contract value the list is expected to keep rises. Press **Mark called** on the first row.
3. Press **3. Model health**, then **Load recent projects**. Permit waits and financing send-backs have moved, and the live model scores worse.
4. Press **Retrain**, then **Promote retrained model**. The live model changes from v1 to v2.
5. Press **4. Data checks**, then **Load partner file**. It accepts 34 rows and holds back 6, each with the broken rule and the team that fixes it.

Visitors share one copy of the data. **Reset sample data** restores it.

## Screens

| Screen | What it does |
|---|---|
| 1. Shared numbers | Four cancellation rates with their SQL, and the median days from signing to install |
| 2. Who to call | Open projects ranked by risk times contract value, with reasons |
| 3. Model health | Live model score, input shift, retraining and the release check |
| 4. Data checks | The partner file, five rules with their owners, and the held rows |

## Why it is built this way

- **Each team's rate is a named SQL query.** The card shows the query and how its projects differ from the agreed set. The limit: it explains the four definitions in `metrics.sql`, not a definition someone keeps elsewhere.
- **A call reason comes from the model's own weights.** The app names up to two inputs that push a project's risk up, or says "no single cause". The limit: it describes the model, not why a customer will cancel.
- **Scores come from projects the model did not train on.** Finished projects are sorted by signing date and the newest quarter is held out. The limit: once recent projects are loaded, the test set comes from those alone, and partner rows are not in it.
- **The server checks a retrained model before it goes live.** Promotion needs an AUC gain of 0.01 and an error score that is no worse, both compared at three decimals, and otherwise the request is refused. The limit: it is one test set, and AUC and error say nothing about money saved.
- **A partner row that breaks a rule is held back.** The five rules cover ids already used by the original or open projects or earlier in the file, unknown status, date order, financing type and contract value. The limit: other faults can get through, and a missing value or an unreadable date can stop the whole load.

![The release check comparing the retrained model with the live one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-energy-cancellation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk in memory]
  G[Seeded data generator] --> D
  D --> Q[SQL on in-memory SQLite]
  D --> M[Logistic regression]
  P[Partner file] --> C[Row rules] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Model | scikit-learn logistic regression on five inputs, NumPy |
| Definitions | SQL on an in-memory SQLite table |
| Page | HTML, CSS and JavaScript with no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cancdesk.api:app --port 8080
```

Then open port 8080 on your own computer. FastAPI lists the API at `/docs`.

## Technical details

- **Privacy:** there is no sign-in, so anyone who can reach the app can mark calls, promote a model or reset the data.
- **Data:** generated from fixed seeds. It lives in memory and is rebuilt on restart.
- **Model inputs:** days since contact, site survey reschedules, financing send-backs, permit wait days and projected bill saving.
- **Tests:** they cover the four definitions, the call list against random calling, retraining and promotion, and the held rows.
- **Limits:** the share of at-risk projects a call saves is a number you choose, not something measured.
- **Not included:** a warehouse, scheduled retraining.
