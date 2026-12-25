# Which rollout steps can you take back?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rollout-reversibility-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a system upgrade runs, the engineer on call needs to know which steps cannot be undone.
This app labels the steps of a sample upgrade as reversible, one-way or check, and says no-go when
the order is unsafe.

**Live demo: [rollout-reversibility-checker.demo.tanglement.ai](https://rollout-reversibility-checker.demo.tanglement.ai)**

The five rollout plans are invented, and nothing is deployed.

![A no-go result with the checks and the safe order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-reversibility-checker/docs/main.webp)

## Try it

1. **Format switch scheduled too early** is already selected. Press **Run it**. It reads "NO-GO", because the new block format comes before the provers can read it. A safe order is printed.
2. Choose **The same rollout, reordered** and press **Run it**. It reads "GO", with the one-way steps marked.
3. Choose **Contract update with nothing after it** and run it. No order fixes it, so it asks you to add a step that validates the result.
4. Choose **Timeouts and log level** and run it. It says no change is proposed.
5. Under "Bad proposals", press **Says go on the plan that switches too early**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Rollout plans | Five plans, shown with each step's effect and what it needs first |
| Checks run by code | For four of the plans: the labels, the blocked steps and the go or no-go, with reasons |
| Record this go/no-go decision (simulated) | Adds your approval to a list while the run is still held; **Reject** records a refusal |
| Bad proposals | Five prepared wrong answers, each sent to the checker |
| Eval | Shows pass or fail for the built-in plans and the bad answers |

## How the AI is kept honest

- **Code recomputes a model's answer.** With **Ask the model first**, a model's proposal is accepted only when its labels, blocked steps, reasons and verdict match what code computes. The limit: both rest on the effect and needs declared for each step. A delete declared as a binary deploy is labelled reversible.
- **The instructions for the engineer come from code.** They are built from the declared steps, not from the model's text. The limit: you choose one of the built-in plans and cannot paste your own.
- **A one-way step needs a check before and after it.** A step that runs before something it needs is blocked too. The limit: any check counts, even one unrelated to that step.
- **A blocked built-in plan gets a way forward.** It prints a safe order, taking ready steps in the order reversible, check, one-way, or asks for a validating step. The limit: approval is still offered on a no-go plan.

![A plan that no order can fix, asking for a validation step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-reversibility-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py]
  E --> D[domain.py: plans and rules]
  E -.->|proposal on request| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory |
| Model | Optional chat completions endpoint |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/rollout-reversibility-checker
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080    # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint to use **Ask the model first**.

## Technical details

- **Effects:** `format`, `onchain` and `delete` are one-way, `binary` and `config` are reversible, and `check` changes nothing.
- **Block reasons:** `needs-later`, `unchecked` and `no-check-after`. One blocked step makes the plan no-go.
- **Model:** on a plan that gets a proposal, when the endpoint is unreachable or the reply holds no braces, the computed answer is shown and the page says so. Some malformed replies, such as null content, return HTTP 500.
- **Privacy:** a model call sends the plan text and, as a visitor id, the first `X-Forwarded-For` address or the client address.
- **Shared state:** visitors see one audit list, which shows the last 50 entries. After 200 runs, new runs reuse one id, so a decision can land on another visitor's run.
- **Eval:** 10 cases written for this repo, and the plan answers it tests come from the rule code itself. It says nothing about accuracy on real plans.
- **Not included:** login, reading real deploy tooling, a database. A restart clears runs and the audit list.
- **Health:** `GET /health` reports the version and whether an endpoint is set.
