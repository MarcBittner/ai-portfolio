# Claim Payment Error Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-payment-error-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A health plan pays some claims that were billed wrong: twice, with too many units, or above the
contract price. Getting the money back later is slow, and outside firms keep a share of it. This
page ranks the claims still waiting to be paid by the money at risk, and says why.

**Live demo: [claim-payment-error-finder-demo.tanglement.dev](https://claim-payment-error-finder-demo.tanglement.dev)**

All members, providers and claims are invented.

![The pre-pay queue, ranked by money at risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-payment-error-finder/docs/main.webp)

## Try it

1. Open **Pre-pay queue**. For December, 200 reviews would stop $33,544 with the model, and $26,198 with payment edits alone.
2. Tick **Only claims no payment edit caught**. Level 5 office visits remain. Press the first row: it scores high because that provider bills level 5 often.
3. Press **Hold payment**, then **Draft provider notice**. The fourth card counts what you held, and a notice appears that is not sent.
4. Press **Model check**. In October and November the model stops $57,190, against $44,927 for the edits alone.
5. Press **Recovery leakage**. It shows fees paid to recovery firms and money not recovered, by kind of error.

## Screens

| Screen | What it does |
|---|---|
| Pre-pay queue | The top 25 claims by risk times amount, the reasons, and hold or pay |
| Model check | Model and edits compared on later months, and by kind of error |
| Recovery leakage | What the plan lost after payment, and what earlier review would have saved |
| SQL | Saved queries and a box for your own, read only |

## How the AI is kept honest

- **The model is scored on later months.** It learns from January to September, and **Model check** uses October and November. The limit: past about 300 reviews a month, more reviewing adds little and the hit rate falls. The data is invented, so the scores say nothing about real claims.
- **A provider's error rate uses earlier audits only.** Each claim sees audits from the months before its own. The limit: another input, the provider's share of level 5 visits, is counted over the whole year, including the months being scored.
- **A score may come with reasons.** The page tries how far the score would fall if one input looked ordinary. It lists up to three inputs worth two points or more. The limits: many claims get no reason. In a sample of 300 December claims, 241 had none. Inputs are tried one at a time, so the points may not add up to the score.
- **A model-written notice is checked by code.** The claim number and the word "record" have to be there, the dollar amount has to match, and three accusing words are refused. If the check fails, standard wording appears with the reason. The limits: the request for the record is not checked. "Our records show an issue. Do not send anything" got through in our test. An accusation in other words, or a wrong date, gets through too.
- **The query box only reads.** The file is opened read only, other statements are refused, and a query is stopped after about three seconds. The limit: recursive queries are refused too, and 100 rows are shown.

![One claim with the reasons for its risk score and a held payment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-payment-error-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Claims generator] --> D[(SQLite file)]
  D --> E[Payment edits in SQL]
  E --> T[scikit-learn training]
  T --> S[Store: queue, check, leakage]
  D --> S
  B[Browser page] --> F[FastAPI routes] --> S
  F --> Q[Read-only query box] --> D
  F -->|optional| M[Chat model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | SQLite file, with the payment edits as SQL |
| Model | scikit-learn gradient boosted trees, with NumPy and joblib |
| Notice wording | A chat completions endpoint set by `LLM_GATEWAY_URL`, optional |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/claim-payment-error-finder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m payerrors.build
pytest
uvicorn payerrors.api:app   # http://localhost:8000
```

## Technical details

- **Data:** 41,227 claims from a fixed seed. December's answers stay outside the database, so the query box does not reveal them.
- **Notice:** without `LLM_GATEWAY_URL` the standard wording is used, and the page says so. The request carries the claim number, service, date, amount and reason. It carries no member id and no API key.
- **State:** holds are kept in memory and shared by visitors. **Reset decisions** or a restart clears them.
- **API:** the routes are listed at `/docs`.
- **Tests:** they cover the model against the edits, the hidden December answers, holds, leakage totals, the query box and rejected notices.
- **Limits:** no real claim formats, no diagnosis codes, no sign-in and no retraining.
