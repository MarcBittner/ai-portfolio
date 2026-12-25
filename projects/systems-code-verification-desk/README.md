# Code Verification Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://systems-code-verification-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

AI-written code can pass its unit tests and still fail when many users hit it at once.
This app has you judge an answer, give a reason, and then runs a deeper check against your verdict.

**Live demo: [systems-code-verification-desk.demo.tanglement.ai](https://systems-code-verification-desk.demo.tanglement.ai)**

The tasks and the answers under review are invented samples.

![An answer under review with a failed race check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/systems-code-verification-desk/docs/main.webp)

## Try it

1. Pick a task and press **Run unit tests**. The answer passes.
2. On the hit counter, press **Reject**, choose Data race and type a reason of at least five words.
3. Press **Run full verification**. The race detector fails the answer, and a corrected version passes beside it, with the difference shown.
4. Press **Add to dataset**, open the Dataset tab and press **Download JSONL**.
5. Open **Scoreboard** and press **Run all tasks** to compare unit tests with the full checks.

## What it does

| Part | What it does |
|---|---|
| Review | Shows the task and the answer, takes your verdict and runs the checks |
| Scoreboard | Runs the sample answers and corrections and shows which unit tests alone would accept |
| Dataset | Lists one record per task you added and downloads them |

## Why it is built this way

- **You judge before you see the result.** The server asks for a verdict, a category and a reason before it returns the answer key. The Scoreboard shows the outcomes without that step.
- **A run decides the verdict.** A failed layer rejects the answer. The limit: a slow or broken check can also count as a failure.
- **One sample answer is correct.** Rejecting it counts as disagreeing. The set is small and written by hand.
- **Records need a holding correction.** A record is offered only when there is a verdict and the corrected version passes its layers.

![The scoreboard after running the tasks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/systems-code-verification-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI routes]
  A --> R[Runner]
  R --> U[Unit tests]
  R --> D[Deeper checks]
  T[Task files] --> C[Build step] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, React 18 built with Vite |
| Checked code | Go, C++, JavaScript and Python |
| Checks | Go race detector, AddressSanitizer with undefined-behaviour checks, and counting tests |
| Storage | No database |

## Run it

You need Python 3.11 or newer, Go, g++, Node and npm.

```bash
cd projects/systems-code-verification-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src python -m codeverify.build
pytest -q
cd web
npm ci
npm run build
cd ..
PYTHONPATH=src uvicorn codeverify.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**What runs.** The answers and corrections are files in `tasks/`, prepared by the build step. You cannot submit your own code.

**Runner.** One check runs at a time, with a time limit. Finished results are cached for a while.

**Records.** They live in the open page and are lost on reload. Nothing about your review is saved on the server.

**Privacy.** No model is called and no account is needed.

**Tests.** `tests/test_desk.py` covers that each sample answer passes its unit tests and gets the expected deeper result, and that corrections pass.

**Not included.** No sandbox for outside code, no user accounts and no shared dataset.
