# Payroll batch ledger guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payroll-batch-ledger-guard-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Payroll is money people are waiting for, so sending a batch of direct deposits twice, or losing
track of one that bounced, is a real problem. This app checks a bank payment file, accepts it,
keeps a double-entry record of each payment and shows whether the books still balance.

**Live demo: [payroll-batch-ledger-guard-demo.tanglement.ai](https://payroll-batch-ledger-guard-demo.tanglement.ai)**

All names, accounts and amounts are invented, and no bank is involved.

![The page with a payment file and the submission result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-batch-ledger-guard/docs/main.webp)

## Try it

The demo keeps one ledger for all visitors, so press **Reset demo ledger** at the bottom first.

1. The page starts with a file where one payment amount was changed. Press **Submit batch**. It is rejected, and the reason shows the two totals that differ.
2. Press **Load good file**, then **Submit batch**. Three payments are accepted. Press **Submit batch** again and you see it was a replay with no new payments.
3. On the first payment press **Settle**, then **Return R01**. It shows as returned and its money goes back to employer funding.
4. Press **Corrupt: drop a ledger leg**. The checks run on a damaged copy and some of them fail.

## What it does

| Part of the page | What it does |
|---|---|
| ACH file | Loads a sample file you can edit, and submits it with an idempotency key |
| Payments | Lists payments and balances, with buttons to settle or return each one |
| Invariants | Four balance checks on the live ledger, or on a copy damaged in one of three ways |

## Why it is built this way

- **The file is checked before payments are written.** It checks the width of non-blank records, the routing number check digit and transaction code of payments, duplicate trace numbers, and the last batch control record's count, hash and credit total. The changed sample is refused with the reason. The contents of the file header and file control records are not checked.
- **A retry of an accepted file does not pay again.** The same key with the same file returns the first batch, and a changed file under that key is a conflict. A file with payments sent again under a new key is stopped by the unique trace number, with a server error that the page wrongly labels accepted.
- **Payment steps post balanced legs.** Money moves between employer funding, in transit and employee paid. Settling a payment twice, or returning a returned one, is refused.
- **The checks can fail.** With a payment pending, each damage button changes a copy of the database so that a check fails. Without one, a damaged copy can still pass.

![A damaged copy of the ledger failing its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-batch-ledger-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[File parser and checks]
  N --> L[Ledger and state rules]
  L --> D[(SQLite in memory)]
  A --> I[Balance checks]
  I --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Storage | SQLite in memory, emptied on restart |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/payroll-batch-ledger-guard
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn plg.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **File format:** records are 94 characters wide, and blank lines are skipped. Payroll credits to checking accounts use transaction code 22, and other codes are refused.
- **Money:** amounts are whole cents. Each state change is one database transaction, and a lock lets one writer in at a time.
- **Payment states:** pending, settled and returned. Return codes are R01 to R04, and the page offers R01.
- **API:** `POST /api/batches` needs an `Idempotency-Key` header. It answers 201 for a new batch, 200 for a replay and 409 for a conflict.
- **Privacy and access:** there is no sign-in, and each visitor sees and can change the same ledger. Do not type real account data.
- **Not included:** no bank connection, no file sending and no same-day or debit handling.
