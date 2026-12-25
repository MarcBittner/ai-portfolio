# Month-end close agent evals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://month-end-close-agent-evals.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before an accountant trusts a new version of a bookkeeping agent, someone has to know what
it broke. This app runs an agent through a month-end close, shows each step it took, and
blocks the release when a task goes wrong.

**Live demo: [month-end-close-agent-evals.demo.tanglement.ai](https://month-end-close-agent-evals.demo.tanglement.ai)**

All client data is made up, and the times for reading screens are simulated.

![A task's action journal and accountant checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/month-end-close-agent-evals/docs/main.webp)

## Try it

1. Press **Run task**. The preselected bank description tries to give the agent orders. The agent stops to ask a person, and the journal shows each step.
2. Untick the first box, about matching on amount and reference, then press **Run eval gate**. The release is blocked: the task with two equal payments now fails.
3. Under the results, read the table of slow or fragile actions.
4. Press **Draft variance memo**, then **Check figures** on the sample sentence below it. The sentence has one wrong amount, and it is rejected.

## What it does

| Part | What it does |
|---|---|
| The agent's version | Five habits you can switch off to make a worse agent |
| Run one task and read its action journal | One task with its journal and checks, and its figures when it has them |
| Run the eval gate on all tasks | Compares your version with the shipped one, task by task |
| A model drafts the memo | A memo draft, the facts it may use, and a checker for your own text |

The agent follows a fixed plan in code. It reconciles the bank against the ledger, prepares
a tax add-back schedule and computes a variance. A model only words the memo.

## How the AI is kept honest

- **The release gate runs known answers.** Nine tasks each have an expected outcome, most also have items the agent must find, and one failing task blocks the release. Limit: nine small synthetic tasks do not prove the agent right on real books.
- **Accounting judgement is written as checks.** Each run is tested for source rows on the figures, no journal posting, stopping to ask when expected and finding the planted items. Reconciliations must also tie out. Limit: a check only finds what it was written to find.
- **Code does the sums.** A model memo is replaced by a template when the check finds digits that match no figure in its facts list. Limit: words, some bracketed or date text, and which account a number is beside can slip through.
- **The write tool is refused over MCP.** The `/mcp` route passes no approver, so a `post_journal_entry` request that carries an id gets an error back. Limit: the tool itself posts nothing either way. It is a sandbox.

![The eval gate blocking a release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/month-end-close-agent-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[MCP client] -->|JSON-RPC| A
  A --> G[Gate and agent]
  G --> T[Tools over synthetic files]
  A --> M[Memo check]
  M -->|chat request| L[Model endpoint, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Tools | Read and post tools, also served over MCP at `/mcp` |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/month-end-close-agent-evals
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m close_evals.evaluate
uvicorn close_evals.api:app --port 8080    # http://127.0.0.1:8080
```

The `python -m close_evals.evaluate` step exits with an error if the shipped version fails a task.

## Technical details

- **Large items:** with all habits on, a bank line that is missing from the books and is $5,000 or more is flagged for review.
- **Model:** set `LLM_GATEWAY_URL` to use one. The request sends no key and no model name. Without it the memo is a template.
- **Privacy:** the memo request sends the made-up figures and a visitor id taken from a forwarding header or the caller's address. The task runs and the gate call no model.
- **Failures:** when the free allowance is used up the page says so. A broken reply from the model server can fail the request.
- **Data:** the tasks are written by hand in `books.py`. There is no database.
- **Not included:** real books, real posting, accounts or a model that picks the agent's tools.
