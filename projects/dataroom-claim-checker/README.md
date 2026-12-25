# Data Room Claim Checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dataroom-claim-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Someone buying a company gets a slide deck full of figures and a folder of messy exports.
This app recomputes the figures from the files and says which claims hold, which are wrong,
and which the files cannot answer.

**Live demo: [dataroom-claim-checker.demo.tanglement.ai](https://dataroom-claim-checker.demo.tanglement.ai)**

The company, its customers and its files are invented. The app reads a built-in set of files; you cannot upload your own.

![Nine deck claims, each with a verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataroom-claim-checker/docs/main.webp)

## Try it

1. Press **Show what ingestion did**. For each file you see how it was read and which rows were set aside, with the reason.
2. Press **Run diligence**. Of nine claims, four are confirmed, three contradicted, one needs review and one cannot be checked.
3. Click the row "Net revenue retention: 124%." to see the formula and the first source rows. The computed value is 109.8%. The row says that 124% appears only if churned customers are dropped.
4. Press **Run DROP TABLE billing** to see the query refused.
5. Press **Run eval**, then **Break it: stop collapsing duplicates**. The gate changes from pass to BLOCKED.

## What it does

| Part | What it does |
|---|---|
| The data room | Reads five files, works out the columns of the data files and sets aside unusable rows |
| Check the management deck | Compares the deck's claims with computed values and shows the trace |
| Ask the room | Answers a question with a metric or a read-only query, or declines |
| Eval | Scores the run against an answer key, by class |

## How the AI is kept honest

- **Claim figures are computed by code.** Code sets the verdict. The limit: with **model plans the tool call** ticked, a model writes the query, and a query can hold its own numbers.
- **A model summary is checked for digits.** It is dropped when it holds a group of digits found neither in the findings nor among a few small numbers. The limit: words, misused numbers and some unusual number forms pass.
- **Bad billing rows are set aside with a reason.** In the billing file these are blank rows, total rows and unreadable months or amounts. An exact duplicate line is counted once. The limit: these rules were built for these files.
- **"Cannot check" is a verdict.** The CAC payback claim has no sales spend to check against. One unreadable invoice turns the receivables claim into "needs review", with the size that would break it. The limit: only the ARR and receivables claims test set-aside rows.
- **The query tool is read-only.** It refuses writes, comments and a second statement, reads four tables and returns at most 40 rows. The limit: there is no time limit, and the word filter also refuses some harmless queries.

![The trace of tool calls and the reconcile step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataroom-claim-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Built-in files] --> I[Ingestion] --> M[Metrics with sources] --> C[Claim checks]
  B[Browser] --> A[FastAPI] --> H[Tool harness]
  H --> C
  H --> Q[(SQLite, read-only queries)]
  I --> Q
  A -->|question or findings, optional| L[Model gateway]
```

The run also checks billing against the profit and loss file in a separate step with its own trace.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Queries | SQLite in memory |
| Page | One static HTML file |
| Model | Optional gateway called over HTTP from the standard library |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later and a Unix shell.

```bash
cd projects/dataroom-claim-checker
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve    # http://127.0.0.1:8020
```

Set `LLM_GATEWAY_URL` to use the model options. Without it the app runs offline. No API key is sent.

## Technical details

- **Privacy:** when a model option is ticked and a gateway is set, your question or the findings go to it, with your address from the `X-Forwarded-For` header or the connection.
- **Gateway default:** the container image sets `LLM_GATEWAY_URL` to a shared gateway.
- **Model faults:** a tool call that the checks reject falls back to keyword rules. A query that is not text, or a reply with no text, can make the request fail.
- **Rules:** deck lines are matched to metrics by patterns, so a differently worded claim can be missed.
- **Eval:** 48 cases in six classes. The eval command also takes a `--variant` option, and `no_dedupe` shows a blocked run.
- **Not included:** uploads, user accounts and stored results.
