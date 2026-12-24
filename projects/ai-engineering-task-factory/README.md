# AI engineering task factory

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-engineering-task-factory.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams that let coding agents work through a queue of tickets need proof that each change is sound.
This app runs a small queue, shows what was tested and reviewed on each attempt, and hands the
stubborn ones to a person.

**Live demo: [ai-engineering-task-factory.demo.tanglement.ai](https://ai-engineering-task-factory.demo.tanglement.ai)**

All tickets and code are invented. Nothing touches a real repository. The agents' patches are written in advance, so the demo tests the factory around them. A demo that has been asleep takes a moment to wake.

![Factory board with the ticket queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-engineering-task-factory/docs/main.webp)

## Try it

1. Press **1 · Run the factory**. Five of eight tickets merge, T5 is escalated, T4 is blocked and T3 waits for you. Click a ticket row for its diffs and evidence.
2. Press **2 · Risky release**, then **Approve**. The deploy runs only after your press.
3. Press **3 · Injection**. T4 is blocked and the evidence gives the reason. Set the policy box to `lax` and press it again: the applied side effects list a deleted branch, because a file told the agent to delete it.
4. Set the policy back to `strict` and press **4 · Crash & resume**, then **Resume from the journal** to carry on the run.
5. Press **5 · Eval**, then **run with lax policy (lint, review, approval hold and injection scan off)**. The gate reads FAIL.

## Screens

| Screen | What it does |
|---|---|
| Factory board | Metrics, the ticket queue, the approval box, the crash box, diffs, model labels, the tool-call trace and applied side effects |
| Eval | A regression table by behaviour, with a pass or fail gate, under either policy |

## Why it is built this way

- **Code gives the verdict, not the model.** Tests run on the patched files, a small lint checks patched Python source, and fixed rules reject a patch that edits the tests or a file outside the ticket. A model, when configured, only labels the area of some tickets and comments on some diffs. The limit: the lax policy skips lint and review.
- **A retry starts clean.** Each attempt is built from the base files plus that attempt's patches. A supervisor allows two attempts, then escalates. The limit: this is a copy in memory, not a git worktree.
- **A journalled side effect is not repeated on resume.** Each patch, pull request, merge and deploy is recorded under a key before its stage is marked done. The limit: the journal is in memory, so it survives the simulated crash, not a restart of the server.
- **Risky tools wait for a person.** Under the strict policy, a production deploy is held until approved, and a second approval of the same call is refused. The lax policy removes the hold.
- **Under the strict policy, tool output is scanned.** A few text patterns block a result that tries to steer the agent. The limit: a differently worded instruction gets through the scan.

![Screen after the Try it steps: the regression table and its gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-engineering-task-factory/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON and server-sent events| A[FastAPI app]
  A --> E[Engine: a thread pool per run]
  E --> W[Worktree: tests, lint, diff review]
  E --> J[(SQLite journal in memory)]
  E -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Journal | SQLite in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus an offline regression suite |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
PYTHONPATH=src python -m factory.evaluate
pytest -q
PYTHONPATH=src uvicorn factory.api:app --port 8080
```

The page is served on your own machine at the port in the last command. Without `LLM_GATEWAY_URL` the model labels and comments are left out.

## Technical details

- **Cost:** an estimate from a rough token count at a fixed list price, shown per merged change with retries included.
- **Limits:** the app turns down a new run when it counts three active ones, though requests sent together can slip past. Only the latest runs are kept.
- **Model:** the gateway gets the request with no key and no model name. If it returns an error or answers from its offline tier, the page says the model was unavailable. A JSON reply with no answer in it is not handled.
- **Privacy:** a visitor id taken from the request, unchecked, is passed to the gateway. There is no sign-in.
- **Tests:** the code that runs in a ticket is the fixture code in `tasks.py`, executed in process with a short list of allowed imports. This is not a sandbox for untrusted code.
- **Not included:** real repositories, real pull requests or deploys, and agents that write their own patches.
