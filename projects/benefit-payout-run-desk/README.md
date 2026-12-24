# Benefit payout run desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefit-payout-run-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A government program pays a batch of people. A bank is slow, a job runs twice, and afterwards
the bank's list does not match ours. This app runs that batch, shows who was paid, and compares
the result with the bank's list.

**Live demo: [benefit-payout-run-desk.demo.tanglement.ai](https://benefit-payout-run-desk.demo.tanglement.ai)**

All recipients, amounts and bank files are invented. No money moves.

![A payout run and its payments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-payout-run-desk/docs/main.webp)

## Try it

1. Press **Run the payout batch**. You see 21 payments created, 19 paid, 2 rejected, 3 recipients held, 4 retried and 21 duplicate submissions blocked.
2. Untick **Idempotency keys on** and run again. The page reports $6,187.50 paid twice.
3. Tick the box again, run, and press **Clean file**. It says "No breaks".
4. Press **File with problems**. Four differences appear, each with our amount and the bank's.
5. Press **Draft the operations note with the model** to ask a model to reword the result.

## What it does

| Part | What you get |
|---|---|
| Run the batch | Switches for rail timeouts, a double submission and repeat protection |
| Results | Counts, money paid out, any double payment and a table of payments |
| Reconciliation | A bank file compared by payment key |
| Operations note | A note written by code, or a model's wording of it |

## How the AI is kept honest

- **The differences come from code.** It matches payments to bank rows by key. The model only rewords the result, so it cannot add a row to the table.
- **Within one run, a repeat submission returns the first payment.** Pressing the button again starts a new run. The key is built from the program and the recipient. With it off and the job submitted twice, people are paid twice.
- **A model note is checked for figures and payment ids not in the result.** Several forms slip past, as do swapped figures and wrong words.
- **A rail timeout is retried under the same key.** A payment gets three attempts at most. The simulated rail only times out on the first, and a bank rejection is not retried.
- **A recipient who fails the identity check is held.** No payment is created for them. The check itself is a fixed flag in the invented data.

![Differences from the bank file and the operations note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-payout-run-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Payout run and ledger, in memory]
  R --> S[Simulated rail]
  R --> C[Reconciliation] --> N[Note] -->|optional| M[Model gateway]
  M --> K[Note checks] --> N
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | in memory only |
| AI | An external model gateway, or a note from code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn payout_desk.api:app --port 8041
```

## Technical details

- **Ledger:** each movement debits one account and credits another. The code checks that funding equals paid out plus in flight. It still balances when people are paid twice, so it does not catch that.
- **Data:** 24 recipients with fixed, seeded amounts in integer cents. With timeouts on, each fifth one times out on the first try. Each eleventh has a bad account.
- **Shared state:** the server keeps one latest run for all visitors. A reconciliation uses it, even if someone else started it.
- **Bank file:** made by the code from the run, so it shows the matching rules and not a real bank.
- **Model use:** set `LLM_GATEWAY_URL` to use a model. If it is unset or the connection is refused, the code's note stays. The result is sent to it, with a visitor id if the request has one.
- **Tests:** they cover retries, repeats, the ledger, the four differences and the note checks.
- **Not included:** real payment rails, sign-in, saved history, network failures between steps and settlement over several days.
