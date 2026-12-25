# Late-label retrain desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://late-label-retrain-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A model scores a trade today, but a dispute may be filed 90 days later. Until then the newest cases
look better than they are, drift alarms fire for the wrong reason, and a retrain learns that risk has
gone away. This desk tells data science teams which alarms are real, and what to do about each.

**Live demo: [late-label-retrain-desk-demo.tanglement.dev](https://late-label-retrain-desk-demo.tanglement.dev)**

The four businesses, their models and all cases are invented.

![Four live models on a Monday, with the plain alarm and the desk's answer side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-label-retrain-desk/docs/screenshot.png)

## Try it

1. Read the first row, **Trade disputes**. The plain monitor says the model predicts too many. The desk says disputes run at 1.41 times what was due by today, and that Pay later is the cause.
2. Press **Train and compare 5 options**. Judged on labels as they stand, the retrain on the newest labels looks best. Corrected for late filing, it is the worst of the five, and another option is chosen.
3. Press **Show what really happened next**. 243 disputes came in. The tempting retrain predicted 98, the chosen one 241, and the chosen one costs least.
4. Press **Open** on **Fraud reports**. Reports now arrive faster, so the desk refuses to decide and gives a date.
5. Press **Move today to** June 26. The same payments are finished now, and the answer is **Leave it running**.

## What it does

| Part | What it does |
|---|---|
| Four live models | The plain monitor's alarm beside the desk's answer |
| Where the model is off | Outcomes seen against outcomes due by today, per segment and score band |
| Has the filing speed changed? | The test that decides whether the correction may be used |
| Train and compare 5 options | Three retrains, a level correction and the live model, tested on unseen cases |
| Note for the business owner | The decision in plain sentences, ready to copy |
| Check your own model | The same check on your file or pasted lines |

## Why it is built this way

- **The desk compares with what was due, not with the total.** Filing speed is learned from older cases, read backwards from the end of the window, as insurers do for late claims. It assumes the past speed still holds, which the next check tests.
- **It says when it does not know.** If outcomes come in faster or slower than before, more risk and earlier filing look the same. The desk then names the day the cases are finished. It can miss a small change of speed.
- **Retrains start from the live model.** Each one learns only what changed, with a penalty for large steps, so eight weeks of cases are enough here. The corrected retrain treats a missing outcome as "not yet", weighted by the age of the case.
- **The simpler change wins a tie.** For **Repeat visits** one number corrects the level. A full retrain does not beat it by more than luck, so it is not chosen.
- **The desk's own errors are measured.** In 1,200 simulated periods where nothing had changed, it asked for a model change in 23. These periods come from the same generator as the sample, so real data can do worse.

![The five options with both error columns, and what really happened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/late-label-retrain-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|settings or your file| A[FastAPI]
  A --> F[File check]
  A --> G[Sample generator]
  F --> M[Filing speed and monitor]
  G --> M
  M --> T[Train and compare]
  T --> R[Settle with finished outcomes]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, uvicorn |
| Statistics | NumPy and SciPy; the estimators and the logistic regression are written here |
| Front end | React 18, TypeScript, Vite, charts drawn as SVG |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn latelabel.main:app --port 8080
```

`python -m latelabel.selfcheck 300` repeats the measurement of the desk's own errors.

## Technical details

- **Privacy:** a file is read in memory, answered and dropped. The page sends it again with each question. There is no database and no sign-in.
- **Your file:** `case_date`, `score`, `outcome_date`, optional `segment` and numeric `x_` columns. At most 80,000 cases, 12 segments and 6 MB. A refused
  file gets a reason, and the line where one line is at fault. Large files are computed one at a
  time, so a crowd waits or is turned away.
- **Settling with later outcomes** needs a file that runs on long enough after the chosen day.
- **Rules:** a segment counts as off when it is outside your limit and Holm's correction for several looks still leaves it below 5%. The groups must also differ from each other. The speed test is a log-rank test at 1%.
- **Tests:** the estimators are checked against cases worked out by hand, and one test proves that outcomes filed after "today" change nothing.
- **Not included:** scheduled runs, a model registry, alerts, and drift in the inputs alone.
