# Payments Platform SLO Program

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payments-platform-slo-program.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A payments platform has many services, and each needs a realistic reliability target, an alert
that fits it and a place in the queue of fixes. This app works those out for four example
services, lets a model propose a plan and checks the plan's arithmetic before approval.

**Live demo: [payments-platform-slo-program.demo.tanglement.ai](https://payments-platform-slo-program.demo.tanglement.ai)**

The services and all their numbers are invented.

![A service with its findings and a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-platform-slo-program/docs/main.webp)

## Try it

1. Press **Mint and redeem API: wants 99.99 on single-AZ**. The stack can deliver 99.351%, so the wanted target is out of reach, and 14 pages a week is too noisy.
2. Press **Try a risky change by hand**, then **Approve**. The change is blocked and approval is refused with the reasons.
3. Press **Ask the model**. The label shows whether the model or the rule planner answered, and the table marks each rule pass or FAIL.
4. Press **Use the rule planner**, then **Approve**. You get the objective and alert definition as text.
5. Press **Run evaluation** to see the offline cases and their results.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four example services, with fields you can edit |
| What the checks find | The highest availability the stack supports, the error budget and the blocking problems |
| Proposed change | A plan from the model, the rule planner or a hand-made risky change, with a check table and before and after |
| Approved output | The objective, the burn-rate alert, the rollout wave and a short audit list |
| Evaluation (offline paths) | Scores the analysis, the checks and the rule planner |

## How the AI is kept honest

- **One set of checks for each plan.** Plans from the model, the rules and by hand go through the same six rules. The limit: a plan in wave 3 is scored as if the noise were already fixed.
- **A blocked plan cannot be approved.** For a recent blocked plan, the server answers with the failed checks. The limit: there is no sign-in, so approving is just a button press.
- **A target may not be quietly lowered.** A plan below the highest listed target that both the stack and the team allow is blocked. The limit: the listed targets start at 99.0, so a stack well below that gets no passing plan.
- **The arithmetic is code.** The ceiling is platform times database times dependency availability. The page threshold is worked out as the burn rate that spends 2% of the budget in one hour, rounded to one decimal, and a plan within about 10% of that passes. The limit: the availability figures are round examples, not vendor promises.

![A risky change blocked by the checks, with approval refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-platform-slo-program/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Propose and judge]
  P --> D[Domain rules and arithmetic]
  P -. on request .-> M[Model gateway]
  A --> L[Proposals and audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, no database |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/payments-platform-slo-program
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m slorollout.evaluate
uvicorn slorollout.api:app --port 8080
```

## Technical details

- **Rules:** the target fits under the ceiling, it is not lowered, alerting uses burn rate, the threshold is close to the figure for the window, a service paged more than 7 times a week goes in wave 3, and the result has no blocking finding.
- **Model:** it gets up to two tries, the second with the reasons the first was blocked or unreadable. With no model configured, the rule planner answers and the page says so. Some malformed answers fail the request.
- **The check table:** its last column shows the failure wording on some rows that passed.
- **Privacy:** no sign-in. The audit list is shared by all visitors. With a model configured, the service name you type, figures from the form and the caller's address go to the model endpoint.
- **Output:** the objective and alert text has not been loaded into any monitoring system.
- **Tests:** the evaluation scores the offline paths only, not a live model.
- **Not included:** real metrics, paging tools or saved history.
