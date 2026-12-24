# Failed Batch Rerun Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://failed-batch-rerun-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A night batch from Oracle Integration Cloud to NetSuite breaks, and in the morning somebody must
decide what to send again. Press resubmit, and some payments are booked twice. This desk sorts the
failures, looks up the unclear ones and plans a rerun that fits the account's call limit.

**Live demo: [failed-batch-rerun-desk-demo.tanglement.dev](https://failed-batch-rerun-desk-demo.tanglement.dev)**

All customers, orders and amounts are invented, and NetSuite is simulated.

![1,100 failed records, the three steps, and what resubmitting them all would do](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/failed-batch-rerun-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 1,100 records failed. Under **Resubmit all, or follow the plan** the plain resubmit, pressed 30 times, books 13 payments twice. It has 1,258 calls of other integrations refused.
2. Press **Look up** 52 records. 30 of the lost calls are found in NetSuite, 22 are not.
3. Under **What goes wrong** choose **The line is cut halfway**, then press **Run it in the practice account**. 5 calls lose their answer and 518 records are not sent.
4. Press **Look up** 5 records, then **Run it in the practice account** again. The page says **All that can be sent is in, and nothing is booked twice.** 10 records need a person, and 9 wait for them.
5. Press **Reset sample data**, then **Look up** 52 records. Set **Calls the account allows at once** to 12. The last sales order is now in at 06:26, a minute after the cut-off.

## What it does

| Part | What it does |
|---|---|
| Look up | Lists the calls with no answer and writes the SuiteQL that asks for them |
| Run the plan | Plays the rerun, with a cut line or a refused sign-in |
| Take it along | The rerun list as CSV: order, lane, instance, key |
| The plan against a plain resubmit | Both ways against the same simulated account, with the open calls over time |
| Why each record failed, and what to do | Up to twelve fault groups, with the records behind them |
| What the account can take | The limit, the other integrations, and seconds a call |

## Why it is built this way

- **A lost answer is not a failure.** After a timeout the record may be there. The desk holds it and what depends on it until a lookup. A later refusal does not settle it. Limit: records without an external ID are looked up by the memo field, so your flow must write the key there.
- **The limit belongs to the whole account.** `lanesAt` in `run.ts` takes off what other integrations use, and makes room before one starts. Limit: their load is what you enter, not measured.
- **Parents go first, and one order gets one call at a time.** If two calls change the same order side by side, one ends in `RCRD_HAS_BEEN_CHANGED`. Limit: the parent is the only link the desk knows.
- **A sign-in that is still broken costs one call.** If a login was refused, the plan sends one test call before the rest. Limit: without an earlier refusal, all calls open at that moment are refused.
- **A stopped run can go on.** Calls that were open go back to the lookup, after ten minutes, because they may still be at work. Limit: the wait is fixed.

![After the line was cut: five calls without an answer, and the plan to go on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/failed-batch-rerun-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[CSV of failed instances] --> R[read.ts: check each line]
  R --> T[triage.ts: fault rules, parents, SuiteQL]
  T --> S[run.ts: account played second by second]
  S --> F[flow.ts: both ways compared, rerun list]
  F --> P[Page in the browser]
  P -->|lookup result, stopped run| T
  A[FastAPI] -->|built files only| P
```

## Stack

| Layer | Choice |
|---|---|
| Rules and simulation | TypeScript, in the browser |
| Screen | React 18, Vite |
| Server | Python 3.11 and FastAPI, for the built files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/failed-batch-rerun-desk
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn rerundesk.main:app --port 8080
```

## Technical details

- **Privacy:** your CSV is read in the browser and is not uploaded.
- **Your own data:** press **Use your own failures**. The comparison assumes the worst: that your lost calls were saved. You paste the query result yourself. The query knows customers, sales orders, fulfillments, invoices and payments; other lost calls go to a person.
- **Resubmit all:** 20 calls at once in the old order, pressed again a minute after each run until a run adds nothing, at most 40 times. Each refused try of another integration counts.
- **Simulation:** a call lasts its usual time, give or take 20 percent.
- **Limits:** 5,000 lines, 20 other integrations, a run of at most six hours. Times have no date, so a batch that crossed midnight is read in clock order.
- **Not included:** a link to a real account, an import of the rerun list into Oracle, correcting bad data, and a token that expires during a run.
