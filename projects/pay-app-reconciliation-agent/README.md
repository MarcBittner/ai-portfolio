# Pay application reconciliation agent

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A contractor's accounts team has to check a subcontractor's monthly bill before paying it. This app reads the bill, compares it with the budget, the approved changes, the accounting records and the lien waiver, and holds payment when a blocking check fails.

There is no live demo at present; run it locally. The sample data is invented.

![A reconciled bill with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-app-reconciliation-agent/docs/main.webp)

## Try it

Start the app as under Run it, then open the page.

1. The clean sample is loaded. Press **Run reconciliation**. The decision shows APPROVE with no findings. Press **Release payment**.
2. Press **Billing errors**, then **Run reconciliation**. Six findings show, each saying where it was found. **Release payment** is refused. Type a reason of at least 15 characters in the box beside it and release: the entry is marked as an override.
3. Press **Change orders, lien waiver and vague line names** and run it. A pending and an unknown change order are caught, and the waiver is short and unsigned. Without a model, two vague line names go to the wrong budget line, are flagged, and add findings.
4. Under **Eval and gate**, pick OVERBILL in **Switch off a check** and press **Run eval**. The gate fails.

## What it does

| Part | What it does |
|---|---|
| Run reconciliation | Reads the text, maps lines to budget codes, runs the checks, and shows approve, review or hold with a short summary. |
| Release payment | Records a release of the computed amount. A blocking finding needs a written reason. |
| Hold | Records that payment is held. |
| Run eval | Scores line mapping and seeded defects on the rules path. |

## How the AI is kept honest

- **Code does the arithmetic.** Totals, retainage and the amount due are integer cents computed by code. The model is asked for no amount that code uses. Limit: the bill's own current payment due is shown but not checked, so a wrong figure there still passes.
- **The model picks only from a short list.** When budget lines score close, the model gets up to three candidates. A code outside that list is not used. Limit: the pick can be wrong.
- **Some summary amounts are compared.** Amounts such as $12,000.00 are compared with the computed figures and the amounts in the findings; an unknown one brings a template instead. Limit: the bill's own claimed due counts as known, and some other spellings, such as words or "5 million", pass.
- **Release over a blocking finding needs a reason.** It must be 15 characters or more. Limit: the text is not judged, there is no sign-in, and findings marked for review do not need one.

![The findings and line mapping for a bill with problems](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-app-reconciliation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Bill as text] --> P[Parser]
  P --> M[Line mapping]
  M --> C[Checks]
  C --> D[Decision and summary]
  D --> R[Release or hold, logged]
  M -. close scores .-> L[Model gateway]
  D -. summary .-> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Model | An optional chat-completions gateway, with a template summary when it is absent |
| Storage | In memory, lost on restart |
| Tests | pytest, and an offline eval with a gate |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pay-app-reconciliation-agent
pip install -e ".[dev]"
pytest -q
python -m payapp.evals                    # exits 1 below the gate
uvicorn payapp.api:app --port 8080        # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a model gateway to use a model. Untick the model box on the page to leave it out.

## Technical details

- **Input:** fixed-format text. Some unreadable amounts, and a missing header, totals or waiver, are rejected with the reason.
- **Checks include:** previous billing in total, retainage, total completed, change order known, approved, its amount and earlier billing, and lien waiver amount, signature and date.
- **Not checked:** the contract number, the claimed earned amount, the balance column, the current payment due, billing beyond a change order's amount, repeated lines and change order descriptions. The waiver date is compared with the period in the bill itself.
- **Data:** one invented subcontract, its budget, change orders and ledger, written in `data.py`.
- **Privacy:** results and the release log are held in memory. With a gateway set, vague line names with their candidate budget lines, up to six findings, the decision, the amount due and the visitor's address are sent to it.
- **Limits:** after 200 stored results the result ids start to repeat.
- **Not included:** sign-in, a database, an accounting system connection, real payments.
