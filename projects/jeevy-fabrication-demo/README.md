# Shop-Floor Data Line

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://jeevy-fabrication-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A weld shop can learn which welds are likely to be faulty, but only if the sensor data is
sound. Networks drop, devices send twice, and an update can change a unit. This app takes in
data from eight simulated stations, sets bad samples aside, and tests a defect model before use.

**Live demo: [jeevy-fabrication-demo.demo.tanglement.ai](https://jeevy-fabrication-demo.demo.tanglement.ai)**

All stations, jobs, welds and inspection results are invented, and the defects follow a made-up formula.

![The line with five faults switched on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jeevy-fabrication-demo/docs/main.webp)

## Try it

1. Open the line tab and press **Run 60 line-seconds**. The eight stations send samples and turn "Healthy".
2. Under **Break the line**, switch on the five faults and run again. W-03 catches up late, W-04 sends duplicates, and W-06 shows "Schema break".
3. Switch on **Register adapter** and press **Replay dead letters**. The samples from W-06 are converted to the right unit and stored.
4. Open the models tab. Press **Build dataset**, then **Train and test**. The gate passes, so press **Promote to champion**.
5. Untick **Shielding gas** and press **Train and test** again. The gate blocks this model, and the promote button is disabled.

## Screens

| Screen | What it does |
|---|---|
| Start | Explains the app and lists a guided walk |
| The line | Runs the stations, switches faults, shows rejected samples and the reason |
| The data | Times three queries on a table without indexes and on one with them |
| The models | Builds the training set, trains, gates, promotes and scores welds |
| Proof | Runs nine checks against the database while you watch |

## How the AI is kept honest

- **A model is promoted only after the gate passes.** The gate compares it with the current champion on held-out jobs and runs five behaviour tests. Without the gas readings, the score fell from 0.796 to 0.649 and the model was blocked. Limit: candidates are judged on the same held-out jobs each time, so many attempts could fit them by luck.
- **Training and test data do not share a job.** The default split goes by job. Choosing the random split put 100 jobs on both sides, and the gate refused. Limit: the gate looks for shared jobs, not for other links such as the same welder.
- **Samples sent twice are stored once.** The database key is session, device and sequence number. Limit: the first version wins. A resend with a corrected value and the same number is counted as a duplicate and dropped.
- **Samples that break the data rules are set aside with a reason.** A 9999 A reading was kept out of the table. Limit: a believable but wrong value passes. So did an unknown device name and a date in 1900.
- **A drifting sensor is flagged, but it still misleads the model.** With the W-07 gas meter drifting, its live welds were flagged as defective. The page warns that the model reads the sensor, not the weld. Limit: the model is not switched off.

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
  G -->|passes| M[Champion model]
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

Needs Python 3.11 or newer and a running PostgreSQL server with an empty database. Set `DATABASE_URL` to your own.

```bash
cd projects/jeevy-fabrication-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://postgres@localhost:5432/postgres
python3 -m pytest -q
uvicorn shopline.api:app --port 8080
```

Then open http://localhost:8080. The first start creates the tables and fills in the history.

## Technical details

- **Privacy:** there is no sign-in. A cookie marks each visitor's samples, datasets and models, which are deleted after 90 idle minutes.
- **Shared part:** the weld history and the two practice indexes on the data tab are the same for all visitors.
- **History:** 100 jobs and 1,506 welds. Seven have no inspection yet and are left out of training, not counted as good.
- **First model:** it was tested on welds it had not seen. On 374 held-out welds, flagging the riskiest 20% found 62% of the defects, against 50% for the simple rules it replaced.
- **Contract:** each schema version has fixed fields, types and physical ranges. See `contract.py`.
- **Queries:** the page runs `EXPLAIN ANALYZE` five times and shows the median.
- **Tests:** `tests/` needs the database. It covers the faults, replay, the gate, a leaking split and the scores.
- **Not included:** real devices, a message broker, device sign-in, and scores checked on real welds.
