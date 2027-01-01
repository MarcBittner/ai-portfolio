# Did the agent handle these refunds right, and what did each one cost?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://refund-run-scorecard-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude](https://img.shields.io/badge/model-Claude-D97757)

A store owner who lets an AI model handle refunds needs to know how many it got right and what each
cost. This app runs 12 requests step by step, checks every step in code, and scores the run against
your definition of a win.

**Live demo: [refund-run-scorecard-demo.tanglement.dev](https://refund-run-scorecard-demo.tanglement.dev)**

The store, orders and requests are made up. The model's answers were recorded once and are replayed.

![A scored run with its cost and a failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refund-run-scorecard/docs/screenshot.png)

## Try it

1. Press **Run the 12 requests**, then **Stop the run in the middle**. The worker process is killed. Press **Resume**. The run ends at 12 of 12, $0.2019, with 3 refunds on record.
2. Set **Each step is given** to **Facts only, no written rules** and press **Run the 12 requests**. You see 10 of 12, $0.2861 and 24 answers sent back. Request 3 shows both tries side by side.
3. Untick **the amount is exact** and **no money over $100 goes out without a person**, and run again. The same setting now scores 9 of 12 for $0.2726, and three refunds over $100 go out without a person.
4. Press **Show 3** to see what each step was given and what was left out. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Steps | Read the request, find the order, decide, draft the refund and the reply, record it |
| Checks | Code compares each answer with the [written rules](src/refundrun/sop.md) and the orders table |
| Second try | A failed answer goes back once with the reason. A second failure sends the request to a person |
| Definition of a win | The right decision, plus your choice of exact amount, the $100 limit, and a stated reason |

Measured with all three extra conditions ticked, each answer recorded once:

| Each step is given | Score | Cost of the run | Model calls |
|---|---|---|---|
| Only what the step needs | 12 of 12 | $0.2019 | 48 |
| Everything | 12 of 12 | $0.2964 | 48 |
| Facts only, no written rules | 10 of 12 | $0.2861 | 70 |

## How the AI is kept honest

- **Code judges, not a model.** [checks.py](src/refundrun/checks.py) applies the rules. The score uses an answer sheet that the run never reads. The limit: "states the reason" is a word pattern, so an odd phrasing can be judged wrongly.
- **Every attempt is saved first.** Answer, verdict, tokens and cost go to SQLite before the next step. A new process continues from there.
- **One refund per request.** The refund goes into a separate ledger under a key made of run and request. Tests kill the worker after every single write and resume it. The ledger comes out the same each time.
- **Failures are real.** Given the rules, the model failed no check in any setting. Earlier, gentler versions of the requests and reply limit passed too. The failures you see come from leaving the rules out.
- **Cost is reported, not estimated.** Each figure is what the command line tool reported for that call, at list price, with prompt caching off. It includes the model's thinking and about 1,229 input tokens that the tool adds itself.

![Two tries of one step, side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refund-run-scorecard/docs/detail.png)

## Who runs it this way

These public articles describe the parts used here:

- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): checks between steps, ground truth from the environment, stopping conditions and an evaluator loop.
- [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents): leave progress behind so that a new session can continue.
- [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents): context rot, and giving a model only what it needs.

How Claude Code runs a step: [CLAUDE.md](CLAUDE.md).

## Architecture

```mermaid
flowchart LR
  B[TypeScript page] --> A[FastAPI]
  A -->|start, kill, resume| W[worker process]
  W --> H[harness.py: steps and checks]
  H --> R[(recorded.json: model answers)]
  H --> D[(SQLite: orders and saved steps)]
  H --> L[(SQLite: refund ledger)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, no framework |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, one folder for each visitor |
| Model | Recorded answers of a Claude model, made with Claude Code |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/refund-run-scorecard
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
pytest -q
python -m refundrun
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a cookie holds a random number that names your folder. Reset and restart delete it. No typed text is accepted.
- **Limits:** three runs at once, 12 runs for each visitor, 200 visitor folders.
- **Data:** the date is fixed at 2027-01-04 so that recorded prompts stay valid.
- **Tests:** each check is tried on a wrong answer.
- **Pace:** recorded answers return at once, so the run pauses after each write to let you stop it.
- **Assumption:** work with a clear right or wrong comes first.
- **Left out:** live model calls, real payments, a chat box, several agents, and a model grading itself.
- **Main choice:** recorded answers, so that cost and score are real and repeatable. Not taken: live calls, which vary between visits.
- **At ten times the size:** a job queue, a database server and parallel model calls.
- **Personal data:** none here. A real store's messages and orders are personal data, so privacy law where its customers live would apply.
