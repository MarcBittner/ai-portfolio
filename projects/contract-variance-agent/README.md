# Contract variance agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contract-variance-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health system can lose money when payments or bills do not follow its contracts, for
example when an old rate is still used. This app compares each line with the contract
wording and shows the clause behind every loss it finds.

**Live demo: [contract-variance-agent.demo.tanglement.ai](https://contract-variance-agent.demo.tanglement.ai)**

All organizations, contracts and transactions are invented.

![The work queue of possible losses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-variance-agent/docs/main.webp)

## Try it

1. Under **Work queue**, press **Investigate** on the top row. You see the clauses read, the loss and a short memo.
2. Press **Approve dispute**. The audit trail records a simulated filing.
3. Press **Investigate** on a row marked **clear**. A check on the base rate alone would call it a loss, but a later clause says otherwise.
4. Press **Run the model arm**. A model reads the clauses the patterns miss, and a score table compares both.
5. Under **Extractor bench**, edit the clause and press **Extract** to compare the pattern and the model.

## What it does

| Part | What it does |
|---|---|
| Work queue | Losses, unread clauses and lines a base-rate check gets wrong |
| Investigation | Reads the contract clauses, prices a line it can read and drafts a memo for a loss |
| Model arm | Reads the awkward clauses and rescores this health system |
| Experiment | Compares three ways of assessing on synthetic data |
| Extractor bench | Tries a pattern and a model on a clause you edit |

## How the AI is kept honest

- **Code works out the dollars.** Code picks the rate and multiplies by quantity, while the model reads clauses and drafts memos. The limit: the memo check compares only dollar amounts, so a made-up percentage can pass.
- **A model's reading is checked against the clause.** The check looks for the reply's dollar amount in the clause text. The limit: the match is loose, so a wrong amount or day can pass.
- **An unread rate clause stops the claim in the queue.** The line is marked unread for a person to check. The limit: an unread exception clause stops only lines flagged for that special case.
- **Design steps are measured.** Three versions run on the same 40 synthetic health systems, with a 95% interval on each gain. The limit: the data and the patterns were written for each other, so this is not accuracy on real contracts.

![A line investigated clause by clause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-variance-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Seeded data generator] --> A
  A --> P[Pattern extractors]
  P -->|unread clause or bench| G[Model gateway]
  G --> C[Grounding check]
  P --> E[Pricing in code]
  C --> E
  E -->|loss memo| G
  G --> M[Memo check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest and an offline experiment |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/contract-variance-agent
pip install -e ".[dev]"
pytest -q
python -m variance.evals
uvicorn variance.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before starting to use a model.

## Technical details

- **Known fault:** a loss found only through a model's reading cannot be approved. The approval recomputes with patterns alone, and the button does nothing.
- **Data:** `data.py` builds 96 lines from a fixed seed. The queue and its totals use pattern readings.
- **Code:** `extract.py` holds the patterns and the grounding check, `agent.py` the assessment and memo check, and `evals.py` the experiment.
- **Privacy:** clause text, including your bench edits, goes to the gateway with a visitor id from the network address or forwarding header.
- **Memory:** model arm readings and the last 50 audit entries are shared by all visitors and cleared on restart. There is no sign-in.
- **Limits:** each item has at most one amendment, one exception and one volume tier. Stop-loss and bundling rules are not modeled.
- **Approvals:** simulated; nothing is filed with anyone.
