# Delivery Bottleneck Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-bottleneck-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A director of engineering who wants faster delivery first has to ask where the time goes. This
app takes each team's median hours per stage and, unless the call is too close, names one stage
to fix first and sets a target for day 90.

**Live demo: [delivery-bottleneck-finder.demo.tanglement.ai](https://delivery-bottleneck-finder.demo.tanglement.ai)**

The teams and their hours are invented. Committing targets is simulated.

![Three teams with a stage to fix first for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-bottleneck-finder/docs/main.webp)

## Try it

1. Pick **Three teams, one quarter** and press **Run it**. Payments is sent to review wait, Booking to CI and Growth to release wait, each with a target.
2. Press **Commit the targets to the team OKRs (simulated)**. The decision shows in the audit table.
3. Pick **One team stuck waiting for review** or **One team stuck in CI and QA**, then press **Run it**.
4. Pick **No single bottleneck** and press **Run it**. No change is proposed, and the reason is given.
5. Press **Leaves out the Growth team** under the bad proposals. It is rejected with the reason.

## What it does

One screen, with these parts:

- **Cases:** four sets of teams with hours for coding, review wait, CI, QA and release wait.
- **Run it:** works out the stage, share of lead time and target by a fixed rule, or declines.
- **Ask the model first:** lets a model propose instead and checks it, unless the rule declined.
- **Result:** the proposal, its checks, the plan and the commit button.
- **Bad proposals:** five wrong plans to try against the checks.
- **Audit:** recent commit and reject decisions.
- **Eval (offline, reproducible):** pass or fail for the built-in cases and bad proposals.

## How the AI is kept honest

- **A proposal must match the rule's numbers.** Code recomputes the stage, share and target for each team. The limit: only those fields are compared.
- **Coding time is not named as the stage to fix.** The rule picks among review wait, CI, QA and release wait. The limit: a problem inside coding itself will not show.
- **A close call gets no answer.** If a team's two largest waiting shares, rounded down, differ by less than 5, no plan is made. The limit: one such team stops the plan for the whole case.
- **A model proposal goes through the same checks.** The verifier that judges the rule's answer judges the model's. The limit: some gateway replies make the request fail.

![A bad proposal rejected with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-bottleneck-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Engine]
  E --> R[Rule]
  E -->|on request| M[Model gateway, optional]
  R --> V[Verifier]
  M --> V
  V --> A
  A --> S[(Memory: runs and audit)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | Memory, lost on restart |
| Page | One static HTML file |
| Model | Optional gateway called over HTTP from the standard library |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/delivery-bottleneck-finder
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m gate.evaluate
.venv/bin/uvicorn gate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to turn on model proposals. No API key is sent.

## Technical details

- **Rule:** share is stage hours times 100 over the team's total, rounded down. The target is 60 percent of the stage hours, rounded down.
- **Fixes:** each waiting stage has one written approach, which goes into the plan.
- **Eval:** 4 cases and 5 bad proposals. They were written for this project, so a pass says the rules behave, not that they suit real teams.
- **Sent to the model:** a fixed instruction, the teams' hours and the rule, a length limit and a visitor identifier taken from the request.
- **Audit:** shared by all visitors, with no login.
- **Known fault:** after 200 runs, new runs share one id, so a decision can land on another visitor's run.
