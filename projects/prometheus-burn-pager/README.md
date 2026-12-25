# Burn-rate pager

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)

An on-call engineer has to know whether a fault is worth waking someone for and which fix is
safe to try. This app decides from how fast the error budget is being spent, names a likely
cause from the evidence and refuses fixes that do not match it.

No public demo is running. The Run it block below starts it on your machine.

The platform, traffic and incidents are invented.

![An incident with its paging decision and burn rates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prometheus-burn-pager/docs/main.webp)

## Try it

1. Start the app as under Run it. "Reward checkout failing" is open and the page reads PAGE.
2. Press **Ask the investigator**. The rules verdict is "a code change just deployed", with the lines it rests on.
3. Press **Roll back the last deploy**. The command is shown and the alert goes quiet.
4. Press "Course progress timing out", then **Roll back the last deploy**. It is refused, because the database is the problem.
5. Press "Sign-in spike, 3 minutes". Nobody is paged. Then press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Five invented incidents |
| Should anyone be paged? | Decision, burn rates over long and short windows, budget left, a chart and the query |
| Find the cause | Rules name the cause, and a model reads the raw evidence when one is connected |
| Fix it | Five actions, checked against the cause; each command is shown and not run |
| Leave a runbook | A draft with steps and commands for the incident |
| Check the checker | A regression run over the five incidents, and the alert rules file |

## How the AI is kept honest

- **Rules decide which fix may run.** The action must match the cause the rules name. Limit: the rules read prepared signals for these five incidents.
- **A model answer is checked for form.** It must name a known cause and cite evidence ids that exist, and the page marks a disagreement. Limit: the check does not test whether the cited lines support the cause.
- **A runbook draft with a stray number is dropped.** A template sentence takes its place. Limit: the match is rough, and wrong words pass.
- **Paging needs two hot windows.** A long and a short window must both pass the threshold. Limit: the thresholds are fixed, from the Google SRE Workbook.

![The fix step refusing a rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prometheus-burn-pager/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Generated request counters] --> E[Prometheus or built-in evaluator]
  R[Alert expressions from objectives] --> E
  E --> D[Page, ticket or quiet]
  V[Incident signals] --> C[Cause rules]
  D --> C
  M[Optional model] -.->|second opinion| P[Page]
  C --> G[Fix gate]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Metrics | Prometheus inside the container image, or a built-in evaluator |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Page | One HTML file, no build step |
| Tests | pytest and an eval script |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m burnpager.evaluate
uvicorn burnpager.api:app --port 8080
```

Then open http://localhost:8080. This uses the built-in evaluator, and the page says so.

## Technical details

- **Windows:** page at 14.4x over 1h and 5m, or 6x over 6h and 30m. Ticket at 1x over 3d and 6h.
- **Rules file:** `/api/rules.yaml` is generated from the objectives in code. Changing the objective on the page re-evaluates the alert and leaves that file as it is.
- **Budget left:** the part of the 30-day window before the three recorded days is assumed spent at 20% of budget pace.
- **Recovery:** what follows a fix is recorded data, not a live system.
- **Eval:** its engine comparison means something only when Prometheus is running. Model answers are not scored.
- **Privacy:** there is no sign-in and no stored state.
