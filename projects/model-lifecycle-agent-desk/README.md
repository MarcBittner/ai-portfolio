# Model Lifecycle Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-lifecycle-agent-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Before a new AI model or prompt goes live, someone has to check its quality, speed, cost and
sign-offs. Here an agent does that check and proposes an answer. Fixed rules then work out the
answer again from the numbers, and overrule the agent when the two differ.

**Live demo: [model-lifecycle-agent-desk-demo.tanglement.ai](https://model-lifecycle-agent-desk-demo.tanglement.ai)**

All releases, people and numbers are invented. The agent is a short script that stands in for a language model, and no model is called.

![A release where the agent says promote and the gate says hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-lifecycle-agent-desk/docs/main.webp)

## Try it

1. Open the page. **Catalog RAG embedding model v3** has already been run. The agent proposes to promote it, and the gate overrules that with a hold: the release would cost 1.52 times its budget.
2. Click **Review summarizer v4 (canary 20%)** and press **Run the agent**. The overall score passes, but Chinese and Portuguese got worse, so the verdict is rollback.
3. Click **Recommendation reranker v2** and press **Run the agent**. The numbers are clean. One region has not signed, and its reviewer is next on shift in 13 hours, so the verdict is hold.
4. Click **Returns triage agent v2** and press **Run the agent**. This time the gate agrees with the agent: promote.
5. Look at **Eval gate** under the list. On 8 labelled releases the gate is right 8 times and the agent alone 3 times.

## What it does

| Part | What it does |
|---|---|
| Releases | Eight model and prompt changes, with their stage and the regions they touch |
| Agent trace | Each tool the agent called, and what the tool returned |
| Final verdict | Promote, hold or rollback, with the reasons |
| Eval gate | The score of the gate and of the agent alone, by type of answer |

## Why it is built this way

- **The agent proposes, the rules decide.** `decide` reads the release's numbers and is not given the agent's proposal. Its verdict is the final one. Limit: it trusts the numbers it gets. A release that comes without language scores passes the language check.
- **A good average does not hide a weak language.** Each of four languages is compared with production, and a drop of more than 0.03 counts as a quality failure. Limit: a drop of 0.03 or less passes, and no check looks at how small drops add up over several releases.
- **A rollback needs a quality failure in a live release.** The same failure before launch gives a hold, and so do cost, speed and missing sign-offs. Limit: a live release that is far over budget is held, not rolled back.
- **The score is worked out again on each page load.** It runs the gate and the agent on the labelled releases. Limit: the labels belong to the same small invented set as the rules. Eight out of eight shows that the rules do what was meant, not how they would do on real releases.

![A live release that is rolled back because two languages got worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-lifecycle-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|JSON| A[FastAPI app]
  A --> P[agent: scripted, calls the tools]
  A --> G[decide: rules on the same numbers]
  P --> T[Tools: eval, monitoring, cost, sign-offs]
  G --> T
  T --> D[data.py: releases, limits, regions]
  E[evaluate.py: score against labels] --> P
  E --> G
  A --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Agent | Plain Python functions with a name and a description, no agent library |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/model-lifecycle-agent-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn lifecycle_desk.api:app --port 8080
```

## Technical details

- **Why the agent is wrong so often:** it looks at the overall score first. If that is under the floor it stops there. If not, it calls the other three tools and proposes to promote whatever they say. It is written that way to give the gate something to catch.
- **Checks in the gate:** overall score of at least 0.82, the drop per language, a p95 response time of 2200 ms at most, monthly spend within budget, and a sign-off from each region the release touches.
- **Score from the command line:** `python -m lifecycle_desk.evaluate` prints the table and exits 1 if the gate misses a label.
- **Clock:** the desk assumes it is noon UTC, so the hours until a shift stay the same.
- **Privacy:** there is no sign-in, and the app saves nothing a visitor does.
- **Tests:** the gate against each label, the overruled cost case, the language case, the missing sign-off, and the API.
- **Not included:** a real model behind the agent, real monitoring data, a way to add a release, and a real rollout.
