# First invoice parallel run

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://first-invoice-parallel-run-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company moves to a new billing system, and the first invoices do not match the old ones. Nobody
wrote down how the old system closed a month, rounded units or split a fee. This app works those
rules out from the old invoices, and says what the invoices cannot prove.

**Live demo: [first-invoice-parallel-run-demo.tanglement.dev](https://first-invoice-parallel-run-demo.tanglement.dev)**

All customers, accounts, usage and prices are invented.

![Old invoices against ours, with 2 of 24 matching](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-invoice-parallel-run/docs/screenshot.png)

## Try it

1. Press **Find the rules behind the old invoices**. Matches go from 2 to 20 of 24. One rule stays open: November has 30 days, so nobody can tell "split by 30 days" from "split by the days in the month".
2. Press **Add October invoices**. October has 31 days, so the rule is settled. Four accounts are left.
3. Read the cause next to each one. Press **Change discount to 15%** for Harrow Dental and **Change start to 4 November 2026** for Pinecrest Tutors. Both now match.
4. Press **Old amount was wrong** for Lumen Courier, whose repeated events were billed twice. Press **Keep on old system** for Ostrava Print, which no single change explains. The verdict turns to "Ready": 23 accounts go live and 1 stays.
5. Press **Start the next customer with these rules**. 10 of 14 invoices match before any search. With the standard rules it is 1.

## What it does

| Part | What it does |
|---|---|
| Rules behind the old invoices | Eight billing rules, the value found for each, and how many invoices the next best value would lose |
| Accounts the rules do not explain | A single cause where one fits, and a decision for each account |
| Old invoices against ours | Old and new total per invoice. Press an account to see the sums behind the new total |
| What to ask the customer | The open questions as text to send. Once all is decided, the agreed rules |
| Use your own files | Usage, contracts and old invoices as CSV, by upload or paste |

## Why it is built this way

- **It searches the whole rule table.** The page prices each old invoice under 2,304 combinations of eight rules and keeps the one that explains the most, to the cent. The limit: a rule outside those eight, such as a yearly commitment, is not found and shows up as accounts that differ.
- **It separates "found" from "fits as well".** When two values of a rule explain equally many invoices, the rule is marked "Not settled" and go-live is blocked until you add a month or enter the customer's answer. The limit: only the months you load can tell values apart.
- **A cause for one account must fit its loaded invoices.** The page tries one changed rule, whole discounts up to 60%, other start dates, and one usage event left out or counted twice. If several fit, it says so. The limit: two changes at once are not tried.
- **An accepted difference is tied to its amount.** If a later rule change moves the amount, the account opens again. If the rules alone then explain the account, the decision is dropped. The limit: decisions live in the open page and end with a reload.

![Rules found, and the accounts that still need a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/first-invoice-parallel-run/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Three CSV files] --> P[files.ts: check and read]
  P --> S[search.ts: find rules, causes, verdict]
  E[engine.ts: price one invoice] --> S
  S --> U[React page]
  A[FastAPI] -. serves the built page .-> U
```

## Stack

| Layer | Choice |
|---|---|
| Page and billing engine | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn. It serves files and `/health` |
| Sample data | A Python script, `tools/make_samples.py` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/first-invoice-parallel-run
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn parallelrun.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** your files are read in the browser tab. The server has no upload route, and a content security policy limits page requests to its own address.
- **Money:** totals are whole cents, computed with `BigInt`. The fee and the usage charge are each rounded half up.
- **Time:** month ends use the zone's own clock changes. A usage time without a zone is refused, with the line number.
- **Limits:** up to 20,000 usage events, 400 invoices and 5 MB per file. One metric per account, prices per 1,000 units, one currency, no tax and no contract end dates.
- **Data:** the sample's old invoices come from a Python script with its own arithmetic. The page reproduces them to the cent, so two implementations agree. The four odd accounts were planted.
- **Tests:** single invoices worked out by hand, the search on both customers, the four planted accounts, and broken files.
- **Not included:** connecting to a billing system, saved work and sign-in.
