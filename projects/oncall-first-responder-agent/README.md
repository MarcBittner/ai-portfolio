# On-call first responder agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://oncall-first-responder-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An alert goes off at night and someone has to work out what broke. This app does the first
round of checks, says what it found or that it cannot tell, and rolls back a release on its
own only for a team with a strong record.

**Live demo: [oncall-first-responder-agent.demo.tanglement.ai](https://oncall-first-responder-agent.demo.tanglement.ai)**

All services, teams, alerts and histories are invented. Actions are simulated.

![A proven bad release, rolled back for a team that allows it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncall-first-responder-agent/docs/main.webp)

## Try it

1. The page opens with `page-101` picked. Press **Run the responder** and wait. The checks appear with who chose each one, severity goes from SEV3 to SEV2, and the rollback is marked executed (simulated) with no human woken.
2. Pick `page-106` and run it. The same kind of fault belongs to another team, so the rollback waits. Press **Approve rollback** or **Reject**.
3. Pick `page-105` and run it. No cause reaches the proof bar, so severity stays and a person is woken with the checks.
4. Read the trust table and the replay eval below. Change **model price, USD per million tokens** and run a page again to see its cost.

## What it does

| Part | What it does |
|---|---|
| Pick a page | Six invented alerts to investigate |
| Checks, in order | Each check, its finding and whether the planner or a model chose it |
| Trust | Each team's record and the level of action it allows |
| Replay eval | Runs all six alerts through the planner and compares with the known answers |

## How the AI is kept honest

- **A model suggests one check, code decides.** It may choose the second check, and its reply must name one open check or the planner chooses. Proof, severity and rollback are decided by fixed rules.
- **The write-up must point at real evidence.** A model analysis needs an id written like [e1] that supports the cause, and ids written that way must exist. Other forms are not read and the wording is not checked, so a wrong or cut-off sentence can pass.
- **Acting alone needs a long record.** The rule is a 95% lower bound on confirmed past pages: 70% to roll back with approval, 82% to act alone. A wrong rollback on record limits a team to proposals. The histories are fixed sample data that runs do not update.
- **Proof has a bar.** The leading cause needs a score of 5 and a lead of 3. The check scores are set by hand, so this shows how the rules behave, not how accurate they would be on real alerts.

![The trust table and the replay eval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/oncall-first-responder-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  F[Invented alerts and check results] --> L[Investigation loop]
  A --> L --> R[Proof, severity and trust rules]
  L -->|optional| M[Model gateway]
  M --> V[Reply checks] --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Data | Fixtures in code, no database |
| Page | One static HTML file with inline scripts |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/oncall-first-responder-agent
pip install -e '.[dev]'
pytest -q
python -m firstline.evaluate
uvicorn firstline.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Loop.** Up to six checks. The planner picks the next check by its value for the time it takes, favouring the leading cause.
- **Severity.** It rises to SEV2 when a cause is proven and at least 5% of customer requests fail.
- **Rollback.** A release proven at fault is the one fix that can run without a person. The approve button changes the page only and is not sent to the server.
- **Cost.** Token counts are estimates. Check time and the cost of waking a person are assumed prices in the code.
- **Model.** At most two model calls per run. With no gateway, the planner and a template do the work.
- **Privacy.** When a gateway is set, alerts and findings go to it, with the visitor's forwarded address when there is one.
- **Not included.** Real monitoring or deploy systems, sign-in, stored history.
