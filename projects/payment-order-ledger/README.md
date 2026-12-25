# Payment order ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-order-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A business that moves customers' money has to know that its own records match the bank's, even when a message arrives twice or not at all. This app keeps each payment in a ledger where both sides must balance, breaks the payment path on purpose, and then matches the ledger to a bank statement.

**Live demo: [payment-order-ledger.demo.tanglement.ai](https://payment-order-ledger.demo.tanglement.ai)**

The accounts and money are invented.

![The balances and the reconciliation breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-order-ledger/docs/main.webp)

## Try it

1. Press **Incoming wire $50**, then **ACH payout $20**. The payout shows under **Payouts pending**.
2. Press **Bank webhook sent 5 times**, **20 payment orders at once** and **One payout confirmed 8 times**. The first two show a balance-only account beside this ledger.
3. Under **Reconcile to the bank statement**, five breaks wait. Press **Ask AI for a fix** on one of the first four, read the journal entry, then press **Approve and post**.
4. Ask for a fix on the message that asks for $5,000.00. It is held for a person and nothing posts.

## What it does

| Part | What it does |
|---|---|
| Create payment orders | An incoming wire or an ACH payout, posted as debits and credits. |
| Try to break it | Three failure runs against the real ledger. |
| Reconcile to the bank statement | Code compares statement rows with ledger references. |
| Account balances | The accounts and the latest journal entries. |

## How the AI is kept honest

- **Code builds the journal entry.** The model reads the bank's memo and names an action from a fixed list. Limit: the breaks come from a sample statement written in the code.
- **An action that does not fit is rejected.** The action has to match the kind of break. Limit: the check compares with a fixed table, so the model adds little to the choice.
- **Posting takes a separate approval.** Nothing from a proposal posts until **Approve and post**. Limit: anyone on the page can approve, and there is no sign-in.

![A rejected model proposal held for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-order-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[(SQLite ledger)]
  A --> R[Break finder]
  R --> M[Model reads the memo]
  M --> C[Code checks the action]
  C --> H[Person approves]
  H --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Data | SQLite |
| Model | An optional chat-completions gateway, with fixed rules without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payment-order-ledger
pip install -e ".[dev]"
pytest -q
./run.sh      # open http://127.0.0.1:8080
```

## Technical details

- **Money:** integer cents. Debits are positive and credits negative, and a journal that does not sum to zero is refused.
- **Concurrency:** for payouts, the write lock is taken before the balance is read, so two payment orders do not spend the same money.
- **History:** triggers reject update and delete statements on ledger entry rows. A mistake is fixed by a new entry.
- **Payouts:** funds move to a pending account when the order is made and leave when it is confirmed.
- **Privacy:** one database per session id, up to 100. With a gateway set, the break type, summary, memo and session id are sent to it.
- **Not included:** a real bank connection, sign-in.
