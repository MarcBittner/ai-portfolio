# Deciding which agent-written pull requests are safe to merge

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-pr-verification-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Coding agents can open code changes faster than a team can review them. This demo picks which
tests a change needs, blocks some known dangers, and sends the judgement calls to a person.

**Live demo: [agent-pr-verification-gate.demo.tanglement.ai](https://agent-pr-verification-gate.demo.tanglement.ai)**

The repository, changes and delivery figures are invented.

![A blocked change with the line that caused it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-pr-verification-gate/docs/main.webp)

## Try it

1. Press **1. An index that would lock the table**. The change is blocked and the line at fault is shown.
2. Press **2. A "flaky test fix" that skips the test**. It is blocked because a test was turned off.
3. Press **3. A safe change merges itself**. The page marks which suites would run.
4. Press **4. A person approves an access change**, then **Approve** or **Send back**. The choice appears in the approval log.
5. Press **6. Evaluation** to see the labelled changes scored by outcome.

## What it does

| Part | What it does |
|---|---|
| Agent pull requests | Ten sample changes, each marked blocked, needs a person or merges itself |
| Test selection | Which of eleven suites would run, their minutes and cost |
| Extra checks to run | A model, or rules, suggests checks and quotes the line meant |
| Model spend router | Picks a notional price tier for a review, lower when the review would pass the spend cap |
| Where each team waits | Simulated hours in CI, review and QA by team |
| Decision record | A short written proposal built from the same figures |

## How the AI is kept honest

- **The model advises, code decides.** The verdict is computed from the changed files before and apart from any model call. The limit: the rules match lines by pattern and are not a real database or infrastructure parser.
- **A suggestion has to quote its line.** Each of the first three suggestions is checked, and one whose quote is not on the cited added line is rejected. The limit: the check does not judge whether the risk or the test makes sense.
- **A blocked change cannot be approved.** The decide route refuses it. The limit: there is no sign-in, so anyone can approve a change that needs a person.
- **An unknown folder runs every suite.** Test selection falls back to running them all. The limit: an effect outside the folders listed for a file can be missed.

![The labelled changes and how each was scored](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-pr-verification-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> G[Gates and test selection]
  A --> R[Review suggestions]
  R -->|optional| M[Model gateway]
  R --> V[Quote check]
  A --> D[Delivery figures and record]
  D -->|optional| M
  A --> L[Approval log]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| Database | None, the approval log is in memory |
| Model | Optional, through a gateway address you set |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn pr_gate.api:app --port 8080     # http://127.0.0.1:8080
python -m pr_gate.evaluate
pytest -q
```

Set `LLM_GATEWAY_URL` to turn the model on. Untick **use the shared free model** to use rules.

## Technical details

- **Blocking rules** are patterns on changed lines. Examples are an index that locks writes, a dropped table or column, the latest image tag, a written-in key, personal data in a log call, a skipped test and a port opened to `0.0.0.0/0`.
- **Person required:** among others, files under `api/auth/`, `db/migrations/`, `infra/` or `deploy/`.
- **Price tiers:** notional. In this demo the small and large tiers call the same model, and the no-model tier calls none.
- **Privacy:** with the model on, a sample change or the delivery figures can be sent to the gateway with your network address.
- **Decision record:** model text is rejected if it has digits absent from the figures, or matches the patterns for claiming an effect.
- **Evaluation:** the labelled cases were written with the rules, so it says nothing about unseen changes.
- **Tests:** they cover the gates, selection, the router, the quote check, the decision record and some routes.
