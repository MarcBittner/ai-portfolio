# Measuring whether a coding agent's output is getting better

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-output-quality-loop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams keep changing what they tell their coding agents and rarely know whether it helped. This
demo scores each version of those instructions on the same five payment tasks, and blocks a
change that breaks a task that used to pass.

**Live demo: [agent-output-quality-loop.demo.tanglement.ai](https://agent-output-quality-loop.demo.tanglement.ai)**

All data is invented. The agent is a scripted stand-in, not a model.

![Scores for four versions of the agent's instructions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-output-quality-loop/docs/main.webp)

## Try it

1. In the first section, v1 has no context and no task passes. Press **Show** beside v1 to read each task's first failing case and the code the agent wrote.
2. Press **Show** beside v2, v3 and v4. The score rises to all five.
3. In the second section press **Try: remove the fee cap and the card rule**. The gate runs the tasks again, blocks the change and names the two that broke.
4. In the third section press **Review this code**. The sample snippet gets four findings, each with a line number and a fix.

## What it does

| Part | What it does |
|---|---|
| Version history | Scores four versions of the instructions and shows each task's code, passed case count and findings |
| Change gate | You switch rules off and press **Propose change**; it compares the result with v4 |
| Code review | Runs the shared checks on a snippet you paste, up to 6,000 characters |

The five tasks are splitting a purchase into installments, capping a late fee, limiting a refund to
what was paid, logging a card without leaking it and finding the next due date.

## Why it is built this way

- **One set of checks for agent and human code.** The function that grades the agent also reviews your snippet. The limit: the checks look for names and shapes, so a card number held in a variable called n is not noticed.
- **A change that loses a passing task is blocked.** The gate runs the tasks before and after and lists what was lost. The limit: it knows these five tasks and their cases, and its verdict is advice on a page; nothing is deployed.
- **Your snippet is parsed, not run.** The review reads the syntax tree. The limit: the agent's own code, written into this project, is run to test it.
- **Each task turns on one rule.** The stand-in writes the careful version when that rule is present and the naive one when it is not. The limit: this shows how to measure, not that a real model would improve the same way.

![A change blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-output-quality-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> E[Scoring engine]
  E --> T[Tasks, rules, versions]
  E --> C[Static checks]
  A -->|your snippet| C
  E --> G[Gate verdict]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Checks | Python's own syntax tree module |
| Page | One static HTML file |
| Database | None |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn quality_loop.api:app --port 8080     # http://127.0.0.1:8080
pytest -q
```

## Technical details

- **Checks:** four kinds: a `/` expression or `float()` with a plain variable named like money, a sensitive name given to `print` or `log` as a positional argument, a bare except, and text of eight or more characters assigned to a name like a secret.
- **Gate:** a change ships when no passing task is lost and the score does not fall.
- **Endpoints:** `GET /health`, `/api/rules`, `/api/history`, `/api/run/{version}`, `POST /api/propose` and `POST /api/review`.
- **Privacy:** a server log can show part or all of a pasted snippet that causes a warning or a crash.
- **Cost:** no model is called.
- **Tests:** they cover the scores, the gate, the checks and some routes.
- **Not included:** a real coding agent, more than five tasks, and a CI step that enforces the verdict.
