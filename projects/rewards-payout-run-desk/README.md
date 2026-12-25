# Rewards payout run desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rewards-payout-run-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company sending reward money to survey takers must not pay anyone twice, even when the payment
provider times out or the job runs again. This app sends one such campaign and then compares the
result with the provider's file.

**Live demo: [rewards-payout-run-desk.demo.tanglement.ai](https://rewards-payout-run-desk.demo.tanglement.ai)**

All data is invented, and the payment provider is simulated.

![A payout run with its totals and the list of payments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rewards-payout-run-desk/docs/main.webp)

## Try it

1. Press **Send the rewards campaign** with all boxes ticked. You see 21 payouts, 4 retried and 21 duplicate submissions blocked.
2. Untick **Idempotency keys on** and press it again. The page reports money paid twice.
3. Tick the box again, send, then press **Clean file**. There are no breaks.
4. Press **File with problems**. Four breaks appear, each with our amount and the provider's.
5. Press **Draft the operations note with the model** and read the line under it.

## What it does

The app is one page with two parts.

| Part | What it does |
|---|---|
| Run the batch | Runs a campaign of 24 recipients, three of them held, paying by gift card, PayPal or bank transfer, with switches for timeouts, double submission and keys |
| Reconcile | Matches settled payments to a generated settlement file by key, lists the breaks and words a note to customer support |

## How the AI is kept honest

- **Code writes the note first.** The reconciliation is worked out and put into sentences by code. The model rewrites that text when you press the button.
- **The note is compared with the facts.** The check looks up `PAY-` ids and plain numbers in the reconciliation text and rejects a note on a mismatch it finds. It is a rough match: some wrong figures pass, such as one written with a comma or in words.
- **A rejected draft keeps the code's note.** So does an HTTP or network error. The page says why, and shows rejected text below the reason. Malformed model replies are not all handled.
- **The same recipient gets the same key.** With keys on, a second submission in the same run returns the first payment. A new run starts from an empty ledger.
- **Money is booked twice over.** Each movement debits one account and credits another, and the page checks that funding equals paid out plus in flight. That balance also holds when someone is paid twice.

![Reconciliation breaks and the operations note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rewards-payout-run-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[engine.py: run, ledger, reconcile]
  A --> L[llm.py: note and checks]
  L -->|optional| M[model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| State | Held in memory |
| Model | Optional, through a gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/uvicorn payout_desk.api:app --port 8000
```

Set `LLM_GATEWAY_URL` for model drafts. Without it the page keeps the code's note.

## Technical details

- **Retries:** each payment gets at most three attempts. A rejection is not retried, and the money goes back to the campaign's funding.
- **Holds:** three recipients are flagged for fraud review and are not sent to the provider.
- **The simulated provider:** with timeouts on, every fifth recipient times out on the first attempt. Every eleventh has a bad account.
- **Settlement file:** the app builds it from its own run. With keys on, the problem version has an amount mismatch, a duplicate, a missing payment and an unknown one.
- **One shared run:** the server keeps the latest run only, so two visitors can overwrite each other.
- **Money:** amounts are integer cents.
- **API:** `GET /health` and `/api/recipients`, `POST /api/run` and `/api/reconcile`.
- **Privacy:** there is no database and no sign-in.
- **Not included:** real gift cards, transfers or provider files.
