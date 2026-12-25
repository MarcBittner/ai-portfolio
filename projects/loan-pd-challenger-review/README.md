# Loan default model: champion against challenger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-pd-challenger-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
![LightGBM](https://img.shields.io/badge/LightGBM-5c8a3a)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A lender of unsecured personal loans has a new model for predicting who will not repay. It
looks better on paper. This app puts it through four checks and says whether to
promote it or hold it.

**Live demo: [loan-pd-challenger-review.demo.tanglement.ai](https://loan-pd-challenger-review.demo.tanglement.ai)**

Every borrower is invented.

![The gate table for the challenger with cash-flow features](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-pd-challenger-review/docs/main.webp)

## Try it

1. Read the gate under **A: cash-flow features**. It says PROMOTE TO SHADOW, with four passing checks. The table below shows it approving 44.7% of applicants against 32.9% for the current model, at a similar bad rate.
2. Press **B: A plus a ZIP income index**. It says HOLD. The model ranks risk a little better than A, but its fair-lending ratio is 0.601, under the limit of 0.80.
3. Press **A: cash-flow features** again, then **Run shadow batch**. Both models score the same 3,000 extra invented applications, and the table counts where they differ.
4. Press **Stretched borrower**, then **Score applicant**. All three models decline, each listing its main reasons.
5. Open **SQL behind the vintage table**, then press **Write memo for this challenger** to get the review note.

## What it does

One page with these parts.

| Part | What it does |
|---|---|
| Pick a challenger and read the gate | Four checks, each with its value, limit and result |
| Out-of-time validation at the same target bad rate | Accuracy, approval and fairness numbers, plus who would be approved or declined differently |
| Calibration by risk decile | Predicted against actual default rate in ten groups |
| Shadow mode on new applications | Both models score a second generated batch |
| Score one applicant, with reason codes | A form, two preset applicants and each model's answer |
| Portfolio and drift | Quarterly loan vintages, their SQL, and drift for five inputs |
| Model review memo | The decision and checks as text |

## Why it is built this way

- **The models are tested on later months than they learned from.** The first 15 months train them, the next 4 adjust their probabilities and the last 5 test them. The limit: the data is generated, so the change over time is one the generator put there.
- **The protected group is not an input to these models.** The group marker is used to compare approval rates. The limit: another input can stand in for it, which challenger B shows, and the current model itself scores 0.789 on that ratio.
- **The decision comes from four limits in code.** A challenger needs a Gini lift of at least 0.02, a calibration gap of at most 2 points, a fair-lending ratio of at least 0.80 and a drift score of at most 0.10, compared after rounding. The limit: approval rate and bad rate are shown but not part of the decision, and the limits are illustrative.
- **Seven inputs are held to one direction.** In both challengers, a change such as more missed payments from lack of funds does not lower predicted risk. The limit: monthly income, loan amount, term, the thin-file flag and the ZIP index have no set direction. "Limited credit history" can be listed for an applicant who has a bureau score.

![Calibration and shadow results for the challenger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-pd-challenger-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Data generator] --> T[build.py: train and test]
  T --> Q[(SQLite in memory: vintage query)]
  Q --> T
  T --> A[report.json and models.pkl]
  A --> F[FastAPI app]
  F --> R[review.py: gate, score, shadow, memo]
  B[Browser page] <--> F
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one static HTML page |
| Current model | scikit-learn logistic regression |
| Challengers | LightGBM with monotone constraints |
| Probabilities | Platt scaling |
| Data | NumPy generator with a fixed seed, SQLite for the vintage query |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. On Linux, LightGBM also needs the OpenMP library (`libgomp1`).

```bash
cd projects/loan-pd-challenger-review
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn pd_review.api:app --port 8080
```

Open port 8080 on your machine. The models are trained on first import, here during `pytest`.

## Technical details

- **Cut-off:** the highest at which approved test loans have a mean predicted default rate of 6% or less.
- **Fair-lending ratio:** the approval rate of the protected group divided by that of everyone else.
- **Reason codes:** up to four inputs that pushed this applicant's risk up, taken from the model's own terms. An applicant can have none. The form has no ZIP field, so B scores the index as missing and can still list it.
- **Shadow:** the batch comes from a fixed seed and is scored in memory. There is no live traffic behind it.
- **Privacy:** form values go to the server for scoring. The code does not store them.
- **Data:** 36,000 loans from a fixed seed, over 24 months.
- **Tests:** they cover the gate, reason codes, thin files, drift and the vintage SQL.
- **Not included:** results for declined applicants (reject inference), real data and sign-in.
