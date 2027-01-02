# Broken sales rows: how many loaves tomorrow?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://broken-sales-row-forecast.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
![AI: recorded Claude answers](https://img.shields.io/badge/AI-recorded_Claude_answers-D97757)

A till update left some bakery sales lines unreadable. This app shows what three ways of handling them do to tomorrow's bread forecast.

**Live demo: [broken-sales-row-forecast.demo.tanglement.ai](https://broken-sales-row-forecast.demo.tanglement.ai)**

The bakeries and sales are made up. Nothing is connected to a real system.

![Tomorrow's loaves and the check on 30 other shops](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/broken-sales-row-forecast/docs/screenshot.png)

## Try it

1. Keep **A. Leave them out.** and press **Make tomorrow's forecast**. You read 2,355 loaves for all 12 shops, and a table of the four shops with broken lines.
2. Choose **C. Let an AI read them...** and press again. You read 2,347 loaves, 8 fewer than with A. Kiln Corner goes from 2 complete days to 9.
3. Press **Old Pump**. The Oct 7 line says only "Seed". The page shows that 2 Seed Crown or 2 Seed Tin would both fit the till's total, so neither is used.
4. Choose **B. Leave them out and mark the day as not known.** and press again. You read 2,327 loaves. Orchard Gate falls from 155 to 132.
5. Open **How the count was made**, then **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Held lines | SQL rules put a bad line aside with its reason |
| Three ways | Leave lines out, mark them not known, or use proven AI readings |
| Forecast | Loaves for tomorrow, per shop and in total |
| Broken lines | Each line, why it was held, what the AI read, the verdict |
| The count | All ways scored on 30 other shops with known answers |

## What the count says

Loaves off per shop, compared with files that have nothing broken: A 2.0, B 4.0, C 2.2. No wrong repair got through: 0 of 73.

So the AI way beats marking the day as not known, but not leaving the lines out. Without any AI, code's own list of damage kinds settles 99 of 120 lines, and the AI way settles 73. The list matches how this data was damaged, so a real till could do worse.

## How the AI is kept honest

- **Likely is not proven.** A reading needs the right price, the right amount, and a day that meets the till's closing total of lines, loaves and money exactly.
- **A second answer blocks the first.** Code builds the other readings that each kind of damage allows. If more than one fits, none is used.
- **It never saw the answer.** Each saved prompt holds broken lines, the line above and the prices. No totals.
- **Nothing was corrected.** The answers are stored as they came.
- **Missing is not zero.** In B and C an unproven day is empty to the model, never a low number.

![The broken lines of one shop with the verdict on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/broken-sales-row-forecast/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Sales files] --> L[loader.py: SQL holds bad lines]
  R[Stored AI answers] --> P[proof.py: closing total]
  L --> P
  P --> V[features.py]
  V --> T[forest.py: exported trees]
  T --> A[FastAPI] --> B[Page]
```

## Stack

| Layer | Choice |
|---|---|
| Data and rules | SQL on SQLite, Python 3.11 |
| Model | scikit-learn HistGradientBoostingRegressor, trained beforehand and walked in plain Python |
| AI | Recorded Claude answers, no live call |
| API and page | FastAPI, Uvicorn, plain HTML, CSS and JavaScript |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/broken-sales-row-forecast
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn breadrows.app:app --port 8080
```

## Who runs it this way

- **Drop the bad row and count it:** [Databricks pipeline expectations](https://docs.databricks.com/aws/en/ldp/expectations): "Invalid records are dropped before data is written to the target", and the count is logged. That is way A. Keeping bad rows apart is one of their [patterns](https://docs.databricks.com/aws/en/ldp/expectation-patterns).
- **Check records against a closing total:** [IRS Publication 1220](https://www.irs.gov/pub/irs-pdf/p1220.pdf), a file with a summary record whose totals are compared with the single records: "The two totals must agree."
- **Empty values:** scikit-learn's [missing values support](https://scikit-learn.org/stable/modules/ensemble.html): the trees learn during training which side a missing value goes to.
- **Time order:** [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) never trains on future data and tests on the past. The split here is over dates, not rows.

## Technical details

- **Privacy:** no sign-in, no uploads, nothing a visitor chooses is stored.
- **Limits:** one fixed evening, five breads, twelve shops. The other readings cover only the damage kinds listed.
- **Data:** `maker.py` makes every file from seeds. The 18 months of history are rebuilt, not stored.
- **Tests:** traps with known answers, training data ends before the update, exported trees match scikit-learn to 1e-9.
- **Model check:** on later dates it was 6.2 to 6.3 loaves off per bread and day. "Same weekday last week" was 9.1 to 9.5.
- **Assumptions:** one line per bread and hour, offers known a day ahead, a closed shop sends a zero total.
- **Left out:** hand correction, uploads, retraining, a live model call.
- **Main choice:** trees exported to JSON, so the server needs no scikit-learn. Not taken: shipping it in the image.
- **At ten times the size:** a server database, and shops run in parallel.
- **People's data:** none held. Real till files might hold some.
