# Team SLO rollout planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-slo-rollout-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One reliability standard has to reach engineering teams that run very differently. For each
team, this app works out what availability target its setup can honestly support, what alert
should wake someone, and when the team should adopt the standard.

**Live demo: [team-slo-rollout-planner.demo.tanglement.ai](https://team-slo-rollout-planner.demo.tanglement.ai)**

The teams and numbers are invented.

![The planner showing what the checks find for a payments team](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-slo-rollout-planner/docs/main.webp)

## Try it

1. Click **Payments team: wants 99.99 on single-AZ**. The checks show a stack ceiling of 99.351%, below the target the team wants, with 14 pages per on-call week.
2. Click **Ask the model**. A label shows which planner answered. The plan is marked passed or blocked, with each check listed.
3. Click **Use the rule planner**, read the checks and the before and after figures, then press **Approve**. The SLO and alert text appears with a short audit log.
4. Click **Try a risky change by hand**, then **Approve**. The plan keeps 99.99 and threshold alerts, and approval is refused with the reasons.
5. Click **Run evaluation** to see the pass counts and each case.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Sample teams, plus editable fields; press **Analyze** after an edit |
| What the checks find | Stack ceiling, error budget, pages per week and findings |
| Proposed change | A plan from a model, the rules or your preset risky change |
| Approved output | SLO and burn-rate alert text, and recent approvals |
| Evaluation | Scores the offline analysis, checks and rule planner |

A plan sets a target, a window, a page threshold, a kind of alert and a rollout wave (1 is ready now, 3 is fix the noise first).

## How the AI is kept honest

- **Code does the arithmetic.** The ceiling multiplies platform, database and one dependency. Code computes the error budget and the page threshold. The limit: a proposed threshold under 10% away from the computed one passes, so 13x is accepted for a 30 day window.
- **The server refuses to approve a blocked plan.** It runs the checks itself and answers a blocked approval with an error. The limit: approval needs no sign-in, and only the listed checks count.
- **The target may not drop just to pass.** A plan must pick the highest listed target that both the stack and the team's wish allow, or higher within the ceiling. The limit: with a ceiling under 99.0, no listed target fits and every plan is blocked, including the rule plan.
- **A noisy team goes in wave 3.** Over 7 pages a week, any other wave fails a check. The limit: the after figures then count 7 pages, which assumes the noise gets fixed.
- **It works with no model.** With no gateway set, or when the connection is refused, a rule planner answers and says so. Its plan goes through the same checks.

A model gets up to two tries. If checks fail on the first, the second is told why.

![A risky change blocked, with each failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-slo-rollout-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rule planner]
  A -->|optional| G[Model gateway]
  R --> C[Checks in code]
  G --> C
  C --> O[SLO and alert text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with an inline script |
| Storage | In process, no database |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/team-slo-rollout-planner
pip install -e ".[dev]"
pytest -q
python -m slorollout.evaluate
uvicorn slorollout.api:app --reload
```

Then open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` before starting the server.

## Technical details

- **Privacy:** with a gateway set, **Ask the model** sends it the team name and figures. The request carries a visitor id taken from the network address or a forwarding header.
- **Memory:** the last 200 proposals and 50 audit entries are kept, and a restart clears them. The page shows the last 5 entries, shared by all visitors.
- **Data:** four sample teams and fixed database availability figures, in `domain.py`. These are round numbers, not vendor promises.
- **Model calls:** `kit.py` looks for a JSON object in the reply text.
- **Tests:** they cover the sample teams, a blocked approval and a stand-in model. The evaluation does not score a live model.
- **Not included:** sign-in, a database, and loading the alert text into a monitoring system. The rendered text is illustrative and has not been tried there.
