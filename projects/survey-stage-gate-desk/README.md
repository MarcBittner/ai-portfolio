# Survey Stage-Gate Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://survey-stage-gate-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health survey program is trying AI for reports, data questions, translation, field checks and
phone interviews. Someone has to say which of these to keep funding, which to stop, and tell the
funder why. This desk holds each tool to a pass mark that was set before its results came in.

**Live demo: [survey-stage-gate-desk-demo.tanglement.dev](https://survey-stage-gate-desk-demo.tanglement.dev)**

All surveys, results and budgets are invented.

![Five workstreams with their verdicts, and the translation tool failing in one language](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/survey-stage-gate-desk/docs/main.webp)

## Try it

1. The page opens on **Multilingual questionnaire design**. French and Portuguese show **Met** and Hausa shows **Missed** at 76.3%. **Why cases failed** lists the causes.
2. Under **What if**, change the Hausa box to 60 and press **Try these targets**. The new result is marked "set after results, does not count", and the verdict stays **Missed**.
3. Press **Go**. The desk asks you to write why you are deciding against the evidence.
4. Choose a workstream under **move unspent funding to**, then press **Stop**. $260,000 moves and the monthly model cost falls.
5. Press **Build funder report**, then **Download report**. Stopped work comes first, with what was learned. **Start over** clears your decisions.

## What it does

| Part | What it does |
|---|---|
| Portfolio | Five workstreams with the evidence verdict, your decision, budget, unspent money and monthly model cost |
| Acceptance criteria | Locked threshold, measured value, 95% interval and verdict |
| What if | Tries another threshold without changing the verdict |
| Decision | Go, hold or stop, with a reason when you disagree with the evidence |
| Funder report | A Markdown report of the decisions, results, causes and money moved |

## Why it is built this way

- **A verdict needs the whole interval on one side.** A share gets a Wilson 95% interval. If the interval crosses the threshold the result is **Unclear** and the advice is to hold. This reflects sampling error in the test cases, not doubt about who graded them.
- **The weakest language counts.** Each language is its own criterion, so a strong French result cannot carry a weak Hausa one. It works for the languages listed in the plan and no others.
- **A new method has to agree with the old one.** The phone interview is compared with face-to-face visits, indicator by indicator, with a limit of 3 points. The interval treats the two groups as separate simple random samples; a clustered survey design would widen it.
- **The plan has a fingerprint.** A short hash of the thresholds and lock date appears on screen and in the report. It shows which plan was used. It is not a signature, so it does not prevent someone with the code from editing the plan.

![The phone interview compared with face-to-face visits on four indicators](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/survey-stage-gate-desk/docs/compare.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|decisions| A[FastAPI]
  A --> G[gate.py: intervals, verdicts, money, report]
  D[data.py: thresholds and invented results] --> G
  G --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with plain JavaScript |
| Data | Generated in code from fixed seeds, no database |
| Tests | pytest with the FastAPI test client, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn stagegate.app:app --port 8080
```

## Technical details

- **No model is called.** The five tools under review are invented, and their test results are generated sample data. The desk is the review step that sits after an evaluation run.
- **State:** the server keeps nothing between requests. Decisions live in the browser tab and are lost when the page reloads.
- **Money:** a stop releases the unspent budget to one workstream that is not stopped. The portfolio total stays the same.
- **Intervals:** the Wilson score interval for shares, and a normal approximation for the difference of two shares.
- **Tests:** they cover the five recommendations, a threshold tried after results, the money moves and the refusals.
- **Limits:** there is no login, no reviewer sign-off, and no import of real evaluation files. Survey weights and design effects are left out.
