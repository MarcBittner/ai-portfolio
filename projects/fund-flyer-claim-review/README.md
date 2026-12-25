# Fund flyer review, claim by claim

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-flyer-claim-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Marketing for a fund has to be checked sentence by sentence before it goes out. This app flags
claims that break a marketing policy, asks a reviewer to decide on each one, and keeps an audit trail.

**Live demo: [fund-flyer-claim-review.demo.tanglement.ai](https://fund-flyer-claim-review.demo.tanglement.ai)**

All funds, flyers, quotes, figures and rules are invented.

![A flyer under review with flagged claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-flyer-claim-review/docs/main.webp)

## Try it

1. The page opens on a retail flyer with five flagged claims. Press **Approve flyer**: sign-off is blocked.
2. On claim 2, a promised payment, press **Waive with reason**. It is refused, because that rule cannot be waived.
3. On each of claims 1 to 5, press **Accept wording**. Each box already holds a suggested sentence.
4. Press **Approve flyer** again. The approved text appears, locked, and the audit trail lists the steps.
5. Press **Run the evaluation**. It shows each rule's score and two sentences the checks miss.

## What it does

| Part | What it does |
|---|---|
| Pick a flyer | Three sample flyers, or paste your own text |
| Review | Each flag shows the rule and the matched words; rewrite, remove or waive |
| Ask the model for wording | A model proposes a sentence, which is run through the checks |
| Audit trail | Flags, decisions and sign-off, with a hash on each entry |
| How good are the checks | 22 labelled sentences scored for each rule |

## How the AI is kept honest

- **The model proposes, code judges and a person accepts.** A proposal that still breaks a rule, or has 0 to 9 digits the original lacks, is shown as rejected. One that passes goes into the box for a person. The limit: a figure reused in a new place passes, and so does "Your returns are assured."
- **Some flags cannot be waived.** The server refuses a waiver on a claim flagged for a promised result, gross without net, a missing past-performance statement or hypothetical returns. The limit: a sentence that starts with "Past performance" is not checked. "Past performance aside, your returns are guaranteed." passes.
- **The finished flyer is checked again at sign-off.** Removing a sentence can take away a warning another one relied on, and approval is then refused. The limit: the second check uses the same patterns.
- **The audit trail is hash-chained.** Entries carry hashes, and the page says if the chain breaks. The limit: there is no secret key. Dropping the newest entries, or recomputing the hashes, goes unnoticed.

![The approved text and the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-flyer-claim-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> R[reviews.py: decisions, sign-off, audit]
  R --> C[rules.py: eight rules]
  A --> E[evaluate.py: labelled sentences]
  E --> C
  A -. on request .-> L[llm.py: model proposal]
  L --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Model | A chat completions endpoint, optional |
| Page | One HTML file with inline script |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fund-flyer-claim-review
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m flyerdesk.evaluate
PYTHONPATH=src uvicorn flyerdesk.api:app --port 8080
```

For model wording, set `LLM_GATEWAY_URL` to the endpoint's base address. The request carries no API key and no model name, so the endpoint must accept that.

## Technical details

- **Rules:** eight, covering promised results, superlatives, net figures, time periods, disclaimers, hypothetical returns, client quotes and safety claims.
- **Document scope:** disclaimers and time periods are looked for anywhere in the flyer, not beside the figure.
- **Waivers:** a waivable flag needs a written reason of 15 characters or more.
- **What is sent:** the model button sends a fixed instruction, the sentence and its rule text, with a visitor address read from the request.
- **Sign-off:** the reviewer name is typed by the visitor. There is no login, so the record does not prove who acted.
- **Privacy:** the newest 300 reviews are held in memory and cleared on restart. Anyone who has a review's id can read it.
- **Eval:** the labelled sentences were written alongside the rules. The gate guards against regressions and does not measure accuracy on new material.
- **Tests:** cover the review flow, the waiver and sign-off refusals, the audit check, the model judge and the evaluation.
- **Not included:** a database, file upload or legal advice.
