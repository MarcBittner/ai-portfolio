# Fraud Rule Backtest Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fraud-rule-backtest-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A fraud team sees a new scheme that its current monitoring rule misses. This desk lets an analyst
write a better rule, test it on 60 days of past activity, and compare it with the live rule.
Alerts then open as cases, and an escalated case comes with a draft report.

**Live demo: [fraud-rule-backtest-desk-demo.tanglement.dev](https://fraud-rule-backtest-desk-demo.tanglement.dev)**

All accounts and transactions are invented.

![The rule editor beside the backtest against the live rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-rule-backtest-desk/docs/main.webp)

## Try it

1. Press **Reset**. The red bar says the live rule catches 0 of 12 scheme accounts. The table beside **2. Your rule** shows 12 of 12, but also 8 honest accounts alerted.
2. In the alert list, find a row with **honest** under **Planted label** and press **Investigate**. The case recommends closing it. Press **Close as false positive**.
3. Set **Then % sent out** to 80 and **Sent out within (hours)** to 120, then press **Run backtest**. **Honest accounts alerted** drops to 0, and the 12 are still caught.
4. Press **Publish to shadow**. The rule appears in a list of shadow rules.
5. Press **Investigate** on a row, then **Escalate and draft filing**. The draft lists the transactions that the checks cited.

## What it does

| Part | What it does |
|---|---|
| Scheme | Four fraud patterns, each with a live rule and a draft rule |
| Your rule | Amounts, time window, counts, device and money sent out, as form fields |
| Backtest | Your rule against the live rule on the same history, and the query that ran |
| Alerts from your rule | The accounts alerted, with their planted label |
| Case | Five checks, a recommendation, the transactions and the decision |

## Why it is built this way

- **A rule is a form, not code.** It becomes one SQL window query. Amounts and counts are passed as bound values, and the window is a checked whole number. The limit: a rule covers one transaction type plus an optional cash-out step, so a longer pattern does not fit.
- **A new rule is shown beside the live one.** Caught accounts, honest accounts alerted and alerts per week come from the same history. The limit: publishing only asks for one caught account. A rule that alerted 300 honest accounts was accepted in our test.
- **Findings point to transactions.** The first look is five fixed checks, not a language model. The draft report is built from the flagged checks and the rows they cite. The limit: a check cites at most 8 rows, so a long pattern is shown in part.
- **The analyst decides.** Overruling the recommendation takes a note of at least 10 characters, and a case with no flagged check cannot be escalated. The limit: the note is not judged, and a closed case can be decided again.

![An escalated case with the checks and the draft report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fraud-rule-backtest-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> F[FastAPI routes]
  F --> R[Rule to SQL and backtest]
  F --> I[Case checks and draft report]
  R --> D[(SQLite in memory)]
  I --> D
  G[Seeded data generator] --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory, with window functions |
| Page | TypeScript, React 18, Material UI, built with Vite |
| Tests | pytest for the API, Vitest for error messages, ruff for style |

## Run it

Needs Python 3.11 or newer, and Node 22 for the page.

```bash
cd projects/fraud-rule-backtest-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest
uvicorn ruledesk.api:app   # http://localhost:8000
```

## Technical details

- **Data:** 370 accounts are generated from a fixed seed. 36 of them follow one of the four schemes, and 14 honest cash businesses look similar.
- **Labels:** the planted labels score the backtest. The case checks do not read them.
- **State:** visitors share it. A restart or **Reset** rebuilds it.
- **Shadow:** publishing stores the rule and its backtest result. There is no live traffic, so a shadow rule does not run.
- **Tests:** they cover each scheme's draft rule, the case recommendations for the first scheme, the cited transactions, the note rule and refused rule values.
- **Limits:** no sign-in, no incoming transaction stream and no filing with an agency. Scores on planted fraud say little about real accounts.
