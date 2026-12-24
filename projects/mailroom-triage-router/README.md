# Sorting scanned business mail

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mailroom-triage-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has its mail scanned at a business address. An old rule set chose what to do with
each envelope. This app reads the scanned text, works out what kind of document it is and
checks where it should go.

**Live demo: [mailroom-triage-router.demo.tanglement.ai](https://mailroom-triage-router.demo.tanglement.ai)**

All customers, checks and notices are invented. Nothing is deposited, sent or shredded.

![A scanned letter and the problems with the route it was given](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailroom-triage-router/docs/main.webp)

## Try it

1. Press **Court summons sent to the shredder**. The finding says the old route is wrong.
2. Press **Use the rule planner**. It routes the summons to alert-legal.
3. Press **Approve**. The mail item appears under Approved output, with a time limit for telling the customer.
4. Press **Try a risky change by hand**, then **Approve**. Shredding the summons is blocked and the approval is refused.
5. Press **Check made out to the wrong company**, then **Use the rule planner**. The check is held for review.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Five invented letters, with fields you can edit |
| Analyze | Shows the detected kind, the correct route and any problem |
| Ask the model | A model proposes the kind and route, then code checks it |
| Use the rule planner | Code proposes them without a model |
| Try a risky change by hand | Sends a fixed shred proposal to the same checks |
| Approve | Shows the output text and records the approval |
| Run evaluation | Runs the test cases written in the code |

A letter read as a check is held for review when the payee differs from the addressee, or when the first date read from it is more than 180 days before the app's fixed date, 2026-12-08.

## How the AI is kept honest

- **A blocked proposal cannot be approved through the app.** The approval request is refused when any check failed. This protects only this app's own approve button and address.
- **The document kind comes from keywords.** A proposal with a different kind is blocked. The keywords can be wrong: a letter that uses none of them is treated as unknown, and a letter can be misread when it uses words of a kind that is looked for first.
- **Check details must match the scan.** For a check, the payee and amount in the proposal must equal the ones read from the text. A badly read scan passes its errors through.

![A shred proposal blocked with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailroom-triage-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Rules in code]
  A -.optional.-> M[Model gateway]
  M --> C[Checks]
  R --> C
  C -->|passed| O[Output text]
  O -->|approved| L[Audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/mailroom-triage-router
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m mailtriage.evaluate
uvicorn mailtriage.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the gateway before starting. Without it **Ask the model** falls back to the rule planner and the page says so.

## Technical details

- **Model call:** the scanned text, the addressee, the app's fixed date, the routing rules and any check failures and the visitor's address are sent to the gateway, plus a short note after a failed first answer. The app asks at most twice, the second time after a blocked or unreadable answer. If the gateway does not answer, the rule planner does. Some malformed gateway replies make the request fail instead.
- **Privacy and limits:** there is no sign-in. Proposals (the last 200) and the audit list (the last 50) are held in memory, shared by all visitors and lost on restart.
- **Kinds:** check, legal notice, tax notice, statement, marketing, package and unknown.
- **Evaluation:** it covers the analysis, the checks and the rule planner, not the live model. The cases were written for this project.
- **Odd input:** a check with no dollar amount written with cents cannot be approved, and an impossible first date makes the request fail.
