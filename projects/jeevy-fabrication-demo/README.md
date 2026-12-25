# Shop-Floor Data Line

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://jeevy-fabrication-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A weld shop can learn which welds are likely to be faulty only if its sensor data is sound. This app takes in
data from eight simulated stations, rejects samples that break its rules, and tests each
new defect model before it can be promoted.

**Live demo: [jeevy-fabrication-demo.demo.tanglement.ai](https://jeevy-fabrication-demo.demo.tanglement.ai)**

All stations, jobs, welds and inspection results are invented.

![The line with five faults switched on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jeevy-fabrication-demo/docs/main.webp)

## Try it

1. If you have visited before, press **Reset demo**. Open the line tab and press **Run 60 line-seconds**. The eight stations send samples and turn "Healthy".
2. Under **Break the line**, switch on the five faults and run again. W-03 shows late samples, W-04 duplicates, W-06 "Schema break" and W-07 "Sensor drift".
3. Switch on **Register adapter** and press **Replay dead letters**. The held W-06 samples are converted and stored.
4. Open the models tab. Press **Build dataset**, then **Train and test**. The gate passes, so press **Promote to champion**.
5. Untick **Shielding gas** and press **Train and test** again. The gate blocks this model, and the promote button is disabled.

## Screens

| Screen | What it does |
|---|---|
| Start | Explains the app and lists a guided walk |
| The line | Runs the stations, switches faults, shows recent rejected samples with reasons |
| The data | Times three queries on an indexed table and on a copy that starts without indexes |
| The models | Builds the training set, trains, gates, promotes and scores welds |
| Proof | Runs nine self-checks while you watch |

## How the AI is kept honest

- **Promotion needs a passed gate.** The gate has five checks: no job in both training and test data, AUC at least the champion's, recall at least 5 points higher, five behaviour tests, and inspection results for at least 90% of welds. Without gas readings, AUC fell from 0.796 to 0.649 and the model was blocked. Limit: the comparison happens at training time. A model that passed earlier can still be promoted later and replace a better champion.
- **The default split is by job.** Each job sits wholly in training or wholly in test. Choosing the random split put 100 jobs on both sides, and the gate refused. Limit: other links, such as the same welder, are not checked.
- **A resent sample is stored once.** The database key is visit, device and sequence number. Limit: the first stored version wins, so a corrected resend under the same number is dropped.
- **A 9999 A reading is kept out of the samples table.** Five sensor readings have allowed ranges. Limit: a believable but wrong value passes, and some rejected samples are not saved for replay, such as a repeat of the same device, number and error type while the first is open.
- **A large gas-flow drift can be flagged.** In a live run with the W-07 meter drifting, the model also flagged a larger share of W-07 welds than in its history. Limit: a small shift or too few samples go unflagged, another fault on the station can hide the flag, and the model stays in service.

![A blocked model with the failed gate checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jeevy-fabrication-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Eight simulated stations] -->|HTTP batches| I[Ingest route]
  I --> C{Data contract}
  C -->|valid| L[(Live samples)]
  C -->|rejected| Q[(Dead letters)]
  Q -->|adapter and replay| L
  H[(Weld history and inspections)] --> F[Feature SQL]
  F --> T[Train and test]
  T --> G{Gate}
  G -->|passes, then promoted| M[Champion model]
  L --> X[Live scores]
  M --> X
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML page with plain JavaScript, no build step |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | PostgreSQL, reached with psycopg |
| Model | Logistic regression written in NumPy; no language model |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database. Set `DATABASE_URL` to yours.

```bash
cd projects/jeevy-fabrication-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://postgres@localhost:5432/postgres
python3 -m pytest -q
uvicorn shopline.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. A cookie lasting 90 minutes marks each visitor's samples, datasets and models. A cleanup deletes the data of visits it counts as idle.
- **Shared part:** the weld history and the two practice indexes on the data tab are the same for all visitors.
- **History:** 100 jobs and 1,506 welds. Seven have no inspection yet and are left out of training, not counted as good.
- **First model:** on 374 held-out welds, flagging the riskiest 20% found 62% of the defects, against 50% for the simple rules it replaced.
- **Bad input:** some malformed values, such as a number too large to be finite, make the whole batch fail with a server error.
- **Tests:** all but one test in `tests/` need the database.
- **Not included:** real devices, a message broker or device sign-in.
