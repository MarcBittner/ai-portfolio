# Analysis Claim Reviewer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://analysis-claim-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Before anyone acts on a company's figures, someone should check them against the raw files. This
app reads five messy files, one of them a management deck, computes the figures again in code, and says
which claims hold, which are wrong and which the data cannot answer.

**Live demo: [analysis-claim-reviewer.demo.tanglement.ai](https://analysis-claim-reviewer.demo.tanglement.ai)**

The company, its customers and its figures are invented.

![Nine claims with computed values and verdicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/analysis-claim-reviewer/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. Press **Show what ingestion did**. The billing file keeps 164 of 168 rows, one duplicate is collapsed, and the customer column is found by elimination.
2. Press **Review the claims**. Four of nine are confirmed, three contradicted, one needs review and one cannot be checked. The deck says retention is 124%; the computed value is 109.8%.
3. Press **What is the CAC payback period?** There is no sales spend in the files, so no answer is given.
4. Press **Run DROP TABLE billing**. It is refused.
5. Press **Run eval**, then **Break it: stop collapsing duplicates**. The computed figures move and the gate shows BLOCKED.

## What it does

| Part | What it does |
|---|---|
| The data room | Which columns were read, how, and which rows were set aside |
| Review every claim | Verdicts, formulas, some source rows and the steps taken |
| Ask the room | A guided or typed question, guarded SQL and arithmetic over results |
| Eval | An answer key, with buttons that break one step on purpose |

## How the AI is kept honest

- **Verdicts come from code.** Where a figure can be computed, the claim is compared with it, and clicking the claim lists a few source rows. A model can pick a tool, write a query or write the summary, but the verdicts do not depend on it.
- **A model summary gets a number check.** A digit number found nowhere in the findings text rejects it, apart from small ones such as claim numbers. Words for numbers and the meaning are not checked.
- **Queries are read only.** A query is one SELECT or WITH statement without comments or write words, run against a database that permits reading four tables. Some harmless queries are refused too. There is no time limit on a heavy query.
- **One common error is named.** A contradicted net retention or yearly revenue claim is retried with departed customers dropped, or duplicates counted twice. No other looser definition is tried.

![The answer to a question the data cannot support](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/analysis-claim-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Five files] --> I[Ingest] --> M[Metrics in code]
  M --> C[Claim check] --> A[FastAPI] --> B[Browser]
  I --> S[(SQLite in memory)] --> A
  A -.->|optional| G[Model gateway]
  M --> E[Eval gate]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Query | SQLite in memory |
| Page | One static HTML page |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and the eval gate |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/analysis-claim-reviewer
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn dataroom.api:app     # http://127.0.0.1:8000
```

To add a model, set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key and picks the model itself.

## Technical details

- **Files:** a billing export, a wide profit and loss sheet, an account list in JSON, a receivables list and the deck text.
- **Columns:** most are matched by name, contents or elimination, and show a confidence. Quarter columns are read from their headers.
- **Trace:** the review logs each step with arguments and results, within a budget of 24. A reconcile step runs in its own context.
- **Offline:** without a model, questions go through keyword rules, so an unexpected wording may get no answer.
- **Privacy:** a typed question goes to the model gateway only if you tick the model box.
- **Not included:** uploading your own files and sign-in.
