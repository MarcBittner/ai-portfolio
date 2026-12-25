# Property platform SLO rollout planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://property-platform-slo-rollout.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

This planner helps a team behind a property management platform set a reliability target (an SLO, the share of time a service should be up) that its stack can support. It also proposes the alert and the rollout wave. A model can suggest the plan, and code checks it.

**Live demo: [https://property-platform-slo-rollout.demo.tanglement.ai](https://property-platform-slo-rollout.demo.tanglement.ai)**

All teams and numbers are invented.

![The planner with a case picked and its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-platform-slo-rollout/docs/main.webp)

## Try it

1. Click **Rent payments: wants 99.99 on single-AZ MySQL**. You see a stack ceiling of 99.351%, 14 pages a week and three blocking findings.
2. Click **Use the rule planner**. The plan passes with a 99.0% target, a 14.4x page threshold and wave 3.
3. Click **Approve**. The SLO and alert definition appears, with a short audit log.
4. Click **Try a risky change by hand**, then **Approve**. The plan is blocked and the reasons are listed.
5. Click **Run evaluation** to see the offline test cases and their results.

## What it does

Four ready cases are provided.

| Part of the page | What it does |
| --- | --- |
| 1 · Pick a case | The cases, their fields and the **Analyze** button |
| 2 · What the checks find | The stack ceiling (platform availability times datastore times dependency) and what is wrong today |
| 3 · Proposed change | A target, window, page threshold, alerting type and wave, each rule marked pass or FAIL, with before and after figures |
| 4 · Approved output | The SLO and alert text, and the audit log |
| Evaluation (offline paths) | Offline test cases and their results |

## How the AI is kept honest

- **The model proposes and code does the checking.** A plan must not exceed the ceiling as shown, must not loosen the target without cause, must use burn-rate alerts, must have a matching page threshold, must put noisy teams in wave 3, and must leave no blocking finding. The limit: the availability figures are illustrative round numbers, so a passing plan is only as good as they are.
- **A blocked plan cannot be approved.** While the app holds a plan, it refuses a blocked one and lists the failed checks. The limit: there is no login, so anyone with a held, passing plan's id can approve it.
- **A failed model answer gets one second try.** The second prompt adds the failed rules, or says the JSON was bad, even when a value was the fault. A second blocked plan is shown as blocked. If the second answer cannot be read, the rule planner's plan replaces it, with a note. The limit: some malformed answers, such as an infinite window length, cause a server error instead.
- **It works without a model.** If no gateway is set, or the connection is refused, the rule planner answers and the page says so. The limit: some other gateway faults cause a server error.

![A risky change blocked, with each failed rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-platform-slo-rollout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> D[Ceiling, findings, rules]
  A -.optional.-> G[Model gateway]
  G -.reply.-> D
  D --> R[Rule planner]
  D --> O[SLO and alert text]
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.11 or newer |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/property-platform-slo-rollout
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m propslo.evaluate   # exit 1 if a case fails
uvicorn propslo.api:app      # http://127.0.0.1:8000
```

To use a model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions`.

## Technical details

**Data and privacy.** The app keeps up to 200 proposals and 50 audit entries in memory, so a restart clears them. When you ask the model, the gateway receives a prompt with the team name you typed, the ceiling, target, window, alerting, weekly pages and deploys, and the findings. It also receives a visitor id.

**Rules.** The page threshold is the burn rate that spends 2% of the error budget in one hour: 3.4x for 7 days, 13.4x for 28 and 14.4x for 30. A threshold within about 10% of that passes. A team with more than 7 pages a week must go in wave 3. A plan may raise the target above what the team asked, as long as it does not exceed the ceiling.

**What to read with care.**
- For a wave 3 plan, the "after" metrics assume pages are at most 7. Nothing in the tool reduces them.
- Some check rows show their failure message even when the row says pass.
- If the ceiling shows below 99.0%, no listed target fits and every plan is blocked.
- The SLO and alert text is illustrative. It has not been loaded into a monitoring system.

**Tests.** `python -m propslo.evaluate` scores the analysis, rules and rule planner; `pytest -q` uses a stand-in model. No live model is scored.

**Not included.** Login and links to monitoring tools.
