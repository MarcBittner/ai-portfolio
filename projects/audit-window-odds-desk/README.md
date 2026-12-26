# Audit window odds desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audit-window-odds-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A security manager at a software company is halfway through a SOC 2 period, and some
controls have already failed. This desk shows which failures can cost the clean report, which
customer contracts depend on it, and what is still worth fixing.

**Live demo: [audit-window-odds-desk-demo.tanglement.dev](https://audit-window-odds-desk-demo.tanglement.dev)**

The company, its records and its customers are invented.

![The odds of a qualified report and five controls week by week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-window-odds-desk/docs/screenshot.png)

## Try it

1. The page opens on **If you change nothing**: a 69% chance of a qualified report, and $1.82m of yearly contracts exposed. In the first control press **Show failures**, 43 of them, then **Add evidence dated today** on one. The rule runs again and the record still fails.
2. Press **Find the best plan**. Eight engineering days bring the exposure to $1.63m. The 43 failed approvals from March stay in the window, because one customer's contract forbids a gap between reports.
3. Press **Assume they accept**. With a letter for 59 days, the audit can start on 1 April. The chance falls to 30% and the exposure to $802k. The page says that the letter must name the 44 failures on record in those days.
4. Set **Engineering days you have** to `0`. The desk searches again and finds the best plan without a fix.
5. Read **For the board**. The text follows the plan on the page. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Answer | Chance of a qualified report, contract money exposed, and the next step |
| What the auditor will test | Five controls with failures by week, the odds, and the cost of a fix |
| Contracts that wait for the report | The money exposed for each customer, and why |
| For the board | A short text without security terms |
| Your limits | Engineering days, sample size, longest gap and days to the report |
| Test your own exports | Takes changes, leavers, findings, vendors and contracts as CSV |

## Why it is built this way

- **Each record on file is tested, not a sample.** `src/auditodds/records.py` holds the written rule of each control and names the reason when a record breaks it. The limit: it trusts the export.
- **The past stays failed.** Evidence dated today goes through the same rule as the original, so a late approval is still late. The limit: the demo has five rules, and yours will differ in detail.
- **Odds are calculated, not scored.** The chance that a sample hits a failure follows from the number of records, failures and draws. A test compares the formula with 20,000 simulated draws. The limit: a real auditor may use other sample sizes and judgement.
- **Known failures are for the auditor to hear.** A later start leaves failures out of the period. The desk counts them, and says that the letter to customers must name them. The limit: the chance covers the sample alone. An auditor who hears of failures may look closer, so the real chance can be higher.
- **It says which customer to call.** For each contract that forbids a gap, the desk searches again as if the customer had agreed to a letter, and shows the largest saving. The limit: one customer at a time.

![Failures in one control, and evidence dated today that does not help](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-window-odds-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[records.py: test each record]
  R --> P[plan.py: windows, fixes, contracts]
  O[odds.py: sample odds] --> P
  P --> T[brief.py: text for the board]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | CSV files in `src/auditodds/sample`, held in memory |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/audit-window-odds-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
uvicorn auditodds.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** your tables go to the server with each request and are not stored.
- **Judging a test:** no failure in the sample is clean. One failure leads to a second sample of the same size. A further failure, or no record left to draw, fails the test. Vendor reviews are noted only and do not cost the opinion.
- **Sample size:** 25 from 250 records on, a tenth below that, at least 5.
- **Best plan:** least contract money exposed, then the lower chance. Exposed money is not a forecast of lost money.
- **Weeks still to come:** they follow the rate of the last 84 days. A fix stops failures from the day it works.
- **Windows:** whole months, at least 3 long, with at most 90 days uncovered unless you change it.
- **Limits:** 3 MB and 20,000 rows for a table, 200 contracts, 8 MB for the five tables together, 3 years for a window. Controls are treated as independent.
- **Not included:** sign-in, links to ticket or code systems, saved plans and advice on audit standards.
