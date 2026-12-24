# Claims model drift desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claims-model-drift-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A health payer uses a model to flag claims that are likely to be denied. One month its numbers
slip, and the team must know why before it changes anything. This desk checks each month, says
whether the data, the model release or the outside world changed, and records who did what.

**Live demo: [claims-model-drift-desk-demo.tanglement.dev](https://claims-model-drift-desk-demo.tanglement.dev)**

All claims are invented.

![Five months of results, with a broken data feed found in September](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-model-drift-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. September is selected and reads **Broken data feed**: `prior_auth` is empty on 79% of claims.
2. Press **Retrain anyway**. It is refused, and the attempt appears in the **Audit log**. Then press **Repair feed and rescore**: September turns healthy.
3. Press **2026-10**, then **Train a challenger**. A table compares the serving model with the challenger. Press **Approve and serve 1.2**: it is refused, because you trained it. Type another name in **Your name** and press it again.
4. Press **2026-11**, then **Roll back to 1.0**. The bad release is replaced and the month turns healthy.
5. Press **Download evidence pack** for the finding, metrics, query and log in one file.

## What it does

| Part | What it does |
|---|---|
| Months | Five months with model version, two scores, input shift, finding and status |
| Finding for one month | The evidence in words, and each input field against its training values |
| Challenger | The new model beside the serving one, on claims that neither trained on |
| Audit log | Accepted months, repairs, rollbacks, trainings and approvals, with name and time. Of the refusals, only the wrong fix and a trainer approving their own model |
| Evidence pack | A Markdown file that keeps the finding as it was before the fix |

## How the AI is kept honest

- **Retraining on a broken feed is refused.** A model trained on that month would learn the fault. The desk calls a feed broken when a field is empty on more than 5% of claims and the scores have dropped, so a gap that does not hurt the scores yet is missed.
- **The finding comes from fixed rules.** The limits for scores, input shift and empty values are printed on the page, and the query behind the empty count can be opened. The rules stop at the first match, so two faults in one month show as one.
- **The person who trained a model is refused as its approver.** Names are compared without regard to case or outer spaces. There is no sign-in, so this stops a slip, not someone who types a second name.
- **A challenger has to beat the serving model.** Both are scored on 2,000 claims kept out of its training, and approval needs a higher AUC. Better is not the same as good: after the October fix, recall is still below the release limit, and the page says so.

![The challenger compared with the serving model, waiting for a second person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-model-drift-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> D[Desk: rules, actions and log]
  D --> Q[(Claims in SQLite, in memory)]
  D --> M[Train and score with scikit-learn]
  D --> E[Evidence pack]
  T[Training job script] --> M
  I[Scoring handler] --> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Model | Logistic regression in scikit-learn, with NumPy |
| Data | SQLite in memory |
| Page | One static HTML file with an inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/claims-model-drift-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn claimdrift.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Data:** 4,000 claims a month from a fixed seed per month. August has more telehealth, September loses a field, October changes what gets denied, and November runs a bad release.
- **Scores:** AUC and recall, against claims from the training month that were kept out of training. Input shift is the population stability index per field.
- **August:** its inputs move sharply but the scores hold, so the action is to accept it and keep watching.
- **Log:** each entry carries a hash made from its content and the hash before it. The desk has no button that checks the chain.
- **Training scripts:** `sagemaker/train.py` and `sagemaker/inference.py` reuse the same model code. The tests run them locally. They have not been run in a cloud service.
- **Privacy:** visitors share one state, and it is lost on restart.
- **Tests:** the finding for each month, the refusals, the evidence pack, the API and both scripts.
- **Not included:** sign-in, scheduled jobs and real claim formats.
