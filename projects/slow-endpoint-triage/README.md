# Slow endpoint triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slow-endpoint-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A partner report has become too slow, and the payment step that follows it should not
pay twice. This app fixes the report one measured step at a time and shows a payment request that
can be sent again safely.

**Live demo: [slow-endpoint-triage.demo.tanglement.ai](https://slow-endpoint-triage.demo.tanglement.ai)**

All partners, events and amounts are invented.

![The same report timed at three stages of a fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-endpoint-triage/docs/main.webp)

## Try it

1. Press **Stage 1: query per partner, no index**, **Stage 2: add the index** and **Stage 3: one grouped query**. The table shows time and query count for each. The first two make 121 queries, the third makes 1, and the grand total is the same.
2. Press **Linear scan**, then **Sorted lookup (bisect)**. The commission total matches, with far fewer comparisons.
3. Press **Reset ledger**, then **Send payout (gateway fails twice, then works)**, then **Send the same request again**. Money moves once and the stored result comes back.
4. Press **Send a payout the gateway never accepts**. The first press after the reset gives up after four attempts and puts it on a dead-letter list.
5. Press **Compare SQLite store and in-memory store**. The page reports whether the totals match.

## What it does

- **Find the slow part and fix it.** Runs one report three ways and measures each on the server.
- **Pick the data structure for the hot path.** Finds the commission rate window for each event by scanning, or by sorted lookup.
- **Make the payout safe to retry.** Retries a simulated gateway and remembers paid requests by key.
- **Keep the architecture changeable.** Runs the report against two stores and compares.

## Why it is built this way

- **Measure, then change one thing.** Stage 2 adds only the index, so its gain has one cause. Times vary with the machine and its load.
- **The tests check query counts and comparison counts, not milliseconds.** The counts stay the same between machines. They do not show that a page will feel fast.
- **A paid request is stored under the caller's key.** Sending the key again returns the stored result without calling the gateway. The ledger is in memory, so a restart or a reset forgets it.
- **The report code depends on a small storage interface.** A SQLite store and a list store both satisfy it. Payouts keep their own ledger and do not use it.

![A payout retried until accepted, then replayed by key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-endpoint-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[report.py]
  R --> S[Storage interface]
  S --> Q[(SQLite in memory)]
  S --> M[Python lists]
  A --> L[rates.py]
  A --> P[payouts.py and simulated gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | SQLite in memory, or Python lists, seeded from a fixed seed |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8091.

## Technical details

- **Data:** 120 partners and 30,000 events, made in the server's memory at start.
- **Comparison counts:** the linear scan counts each window it looks at. The sorted lookup count is worked out from the number of windows and is not counted step by step.
- **Retries:** up to four attempts. The wait between them doubles from 0.1 s; the demo prints the waits and does not sleep.
- **Keys:** the `Idempotency-Key` header must be 4 to 64 characters. A dead-lettered request is not stored as paid, so sending it again tries again.
- **Privacy:** no sign-in and no personal data. Visitors share one ledger, so another visitor can reset it.
- **Tests:** they cover the three stages, both lookups, payment retries, both stores and the web routes.
- **Not included:** a real payment gateway and a database that keeps data.
