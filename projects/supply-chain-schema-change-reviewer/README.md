# Review of a database change before it ships

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supply-chain-schema-change-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent has written a change to the database that tracks lots, shipments and
inventory. This app reads a short list of facts about the change and says whether it can go
in or what the author must fix first.

**Live demo: [supply-chain-schema-change-reviewer.demo.tanglement.ai](https://supply-chain-schema-change-reviewer.demo.tanglement.ai)**

Every table, row count and change is invented, and marking a review done is simulated.

![The facts about a database change and the review of it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-chain-schema-change-reviewer/docs/main.webp)

## Try it

1. Pick **A required column on the shipments table** and press **Run it**. The finding is table-rewrite, with the steps to fix it.
2. Press **Mark review done (simulated)**. This records a simulated approval.
3. Pick **An index on the big table** and press **Run it**. The fix is to build the index concurrently.
4. Pick **The same conversion, done right** and press **Run it**. There are no findings.
5. Press **Approve NOT NULL on 12M rows** under **Bad proposals**. It is rejected.

## What it does

| Part | What it does |
|---|---|
| Cases | Six invented database changes |
| Run it | Works out the findings in code |
| Ask the model first | A model proposes the review, then code checks it |
| Bad proposals | Five hand-written wrong reviews you can send to the checker |
| Audit | Recorded decisions |
| Eval (offline, reproducible) | Runs the six cases and five wrong reviews and shows each result |

The app does not read SQL. Each change is described by facts typed into the code: table size, whether a required column is added, how an index is built, who reads a dropped column and which unit factor is used.

## How the AI is kept honest

- **Code works out the findings again.** A model review is used only if its list of findings and its verdict match what code derives from the facts. Its summary is only checked for length, so its wording can still be wrong.
- **Size decides two findings.** A required column with no default, or a plain index build, is flagged only on a table over 1,000,000 rows. Smaller tables get no flag from these two rules.
- **A dropped column needs its readers listed.** The change is flagged when the facts name something that reads the column. A reader missing from the facts is not found.

The unit rule expects 423.776 board feet per cubic metre and flags a factor more than 0.01 away.

![A wrong review rejected with the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-chain-schema-change-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Finding rules in code]
  A -.optional.-> M[Model gateway]
  M --> V[Verifier]
  R --> V
  V --> P[Result on the page]
  P -->|approve or reject| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/supply-chain-schema-change-reviewer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to make **Ask the model first** reach a model. Without it the page says no model answered, except where no model is asked.

## Technical details

- **Cases:** six changes written in the code.
- **Model call:** the change facts, the instructions and the visitor's address are sent to the gateway. A reply labelled as the gateway's offline tier counts as no answer.
- **Wrong shapes:** a reply whose content is null, or a wrongly typed field, can make the request fail instead of falling back.
- **Privacy and limits:** there is no sign-in. The audit list is shared by all visitors, held in memory and lost on restart. After 200 runs, two people using it at once can approve each other's run.
- **Eval:** the cases were written for this project, so a pass says nothing about accuracy on real migrations.
