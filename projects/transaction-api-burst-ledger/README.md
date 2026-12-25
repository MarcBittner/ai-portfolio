# Payment API under burst load

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transaction-api-burst-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Payment systems get the same request twice and many requests at once. This app fires such a
burst at a small ledger and shows that each payment posts one time and the books still add up.
It also lines the ledger up against a bank statement.

**Live demo: [transaction-api-burst-ledger.demo.tanglement.ai](https://transaction-api-burst-ledger.demo.tanglement.ai)**

The accounts, money and bank statement are invented.

![Balances and the results of the failure tests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transaction-api-burst-ledger/docs/main.webp)

## Try it

1. Press **Incoming wire $50**, then **ACH payout $20**. The payout is held as pending and both appear in the journal.
2. Press **240 concurrent API calls, 64 in flight**. You see 120 posted once, 120 replays, calls per second, p95 latency and "books balanced".
3. Press **Bank webhook sent 5 times**. A simple balance is credited $100, the ledger $20.
4. Press **20 payment orders at once** and **One payout confirmed 8 times**. The extra ones are refused.
5. Press **Ask AI for a fix** on a difference, read the entry and press **Approve and post**. For the message asking for $5,000, nothing is posted.

## What it does

| Part | What you get |
|---|---|
| Payment orders | An incoming wire and an outgoing payout with balances |
| Failure tests | Four runs that try to double a payment or overdraw |
| Reconciliation | Differences from the bank statement, with a proposed action for each |
| Journal and balances | The latest entries with their debits and credits |

## How the AI is kept honest

- **The type of difference decides what posts.** Code computes the amounts. The model names an action, and one that does not fit is rejected. When its action fits, its reason text is shown unchecked.
- **A fix posts on an approve call, not on a proposal.** The page asks you first. There is no sign-in, so the server does not know who approved.
- **In one ledger, a key posts once.** A retry under a new key can pay twice.
- **A payout larger than the balance is refused.** The write lock is taken before the balance is read. This relies on one SQLite file with one writer.
- **Triggers block update and delete statements on ledger entries.** Payout and card records can change. Someone with write access to the database file can get around them.

![A difference from the bank with its proposed journal entry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transaction-api-burst-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[(SQLite ledger per visitor)]
  A --> R[Reconciliation] --> L
  R -->|Ask AI for a fix| M[Model gateway] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | SQLite in a temporary folder |
| AI | An external model gateway, or fixed rules |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh
```

## Technical details

- **Money:** integer cents. Debits are positive and credits negative, and a journal that does not sum to zero is refused.
- **Model use:** set `LLM_GATEWAY_URL`. Without it, or when the connection is refused, fixed rules propose the fix and say so. The difference, its bank memo and the session id are sent.
- **Returned payments:** what is no longer in the customer balance is booked as money owed.
- **Load figures:** they are timed on the server that runs the page and are not a capacity claim.
- **Limits:** 100 visitor ledgers. The least recently used one is deleted, and a very full one blocks new orders until you press **Reset**.
- **Not included:** real bank connections, sign-in, more than one server and long-term storage.
