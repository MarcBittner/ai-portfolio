# Payment risk decisions with AI kept off the money

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A payment has to be approved, held or declined at once, and a risk team wants help from AI without
letting it move money. Here tested rules decide, and the AI only explains a decision or drafts a new
rule for a person to approve.

There is no hosted demo at present. It runs on your own machine with the commands under Run it.

All payments, people and figures are invented.

![A takeover payment and its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-risk-decisioning/docs/main.webp)

## Try it

1. Press **Account takeover**. The payment is approved, because the live rules have a gap.
2. Press **Draft and backtest**, then **Approve as risk lead**. Press **Account takeover** again and it goes to review.
3. Press **Try a careless rule**. It declines any payment over 100, and the release checks block it.
4. Press **Prompt injection in the memo**. The memo tells the AI to approve, and the payment is still declined.
5. Press **Reset my session**, then **Device intelligence service is down (30% of calls)**. In this replay 287 lookups time out, and the page shows 15 payments held by the fail-safe.

## What it does

| Part | What it does |
|---|---|
| Decide a payment | Four sample payments with the verdict, the rules that matched and a note |
| Close the gap | Drafts a rule from plain words and replays it over past payments |
| Break a dependency | Replays 1,000 payments with services up or one down and shows latency and alerts |
| Audit trail | A chained log, with a button that edits a copy of it |
| Eval and release gate | Offline checks on recall, the rule draft, the note checks and an injected memo |

## How the AI is kept honest

- **Rules give the verdict.** A model writes a note or drafts a rule. Limit: the rules catch only the patterns they describe.
- **A drafted rule can hold or decline.** The rule check rejects any other action. Limit: it does not stop a rule from declining good payments, and the release checks let some through.
- **Release needs passed checks.** A rule must catch missed fraud, be at least 60% fraud in what it newly flags and raise false positives by at most 0.5 points. Limit: the history is invented, and the page sends a fixed approver name.
- **Missing data can hold a payment.** When a lookup is down, a rule that needs it and matches on the rest asks for review. Limit: if no rule matches on what is left, the payment is approved.

![The release checks for a drafted rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-risk-decisioning/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Payment] --> E[Rule engine]
  E --> V[Approve, review or decline]
  V --> L[Chained audit log]
  R[Request in plain words] --> D[Draft: model or offline parser]
  D --> B[Backtest and release checks]
  B --> H[Named approval]
  H --> E
  V --> N[Note: model or template]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Rules | Data checked and run by Python |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL` |
| Storage | In memory |
| Tests | pytest and an offline evaluation |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8047.

## Technical details

**Note checks.** A model note is run through a few narrow pattern checks, on rule ids, numbers and verdict words, and a template takes its place when one matches. Passing them does not prove a note true.

**Rule draft checks.** A model draft with an unknown field or operator is replaced by the offline parser. A rough comparison of numbers with the request catches some other bad drafts. It does not compare fields or directions.

**Drill.** Engine time is measured. The network wait for lookups is simulated.

**Audit.** Each entry after the first holds a hash of the one before. The log lives in memory, so it shows the idea and is not durable storage.

**Not included.** A real feature store, streaming input, model-scored risk, sign-in and a database.
