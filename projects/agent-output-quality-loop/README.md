# agent-output-quality-loop

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A small system for making a coding agent's output better over time, and proving it. The agent writes five payment-plan functions (split a purchase, cap a late fee, clamp a refund, keep a card number out of a log, find the next due date). Every change to what the agent is told is scored against the same behaviour cases and the same shared checks, and a change that makes anything worse is blocked before it ships.

All data is synthetic. The agent is a deterministic stand-in, labelled as such on the page, so each change in score comes from exactly one rule and the run costs nothing.

**Live:** https://agent-output-quality-loop.demo.tanglement.ai (or run it locally with the steps below).

## Try this (about three minutes)

1. Open **section 1**. Version v1 has no context: 0 of 5 tasks pass. Click *Show* on v1 to see each failure, for example installments that are floats and do not add up to the price.
2. Click v2, v3, v4. Each adds one kind of help (context, a guardrail, a test rule, a skill) and the score climbs to 5 of 5. Open a task to see the code the agent wrote and the check notes.
3. In **section 2** press *Try: remove the fee cap and the card rule*. The change looks like a harmless prompt tidy-up. The gate re-runs everything and blocks it, naming the tasks that used to pass.
4. In **section 3** press *Review this code*. The same shared checks that grade the agent review a human snippet: float money, a card number in a log call, a bare except, a hard-coded secret, each with a line number and what to do instead.

## Why it is built this way

- **Measure first.** A context change is only an improvement if a fixed set of cases says so. The history table is the evidence.
- **One set of checks for everyone.** The static checks are plain functions used on agent output and on human code, so a lesson learned once protects both.
- **Small changes, a gate that is cheap to run.** The whole suite runs in milliseconds with no model call, so it can sit in every CI run.
- **Money is integer cents.** The cases are about shopper money and shopper data on purpose.

## Technical details

- Python 3.11, FastAPI, one HTML page, no database.
- `tasks.py` holds the tasks, the naive and careful implementation of each, the rules and the four context versions.
- `engine.py` executes the agent's source against each task's cases, adds the static findings, and implements the gate (`propose`).
- `checks.py` is an AST pass: float-money, log-sensitive, bare-except, hardcoded-secret.
- Endpoints: `GET /health`, `/api/rules`, `/api/history`, `/api/run/{version}`, `POST /api/propose`, `POST /api/review`.
- Run: `pip install -e .[dev] && pytest -q && uvicorn quality_loop.api:app --port 8080` (from `projects/agent-output-quality-loop`).
