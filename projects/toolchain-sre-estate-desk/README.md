# Running shared developer tools like a service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://toolchain-sre-estate-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Hundreds of engineers can stall when the shared package store or code host is slow. This page
is a desk for the team that runs those tools: who uses them as intended, how much failure
each one can still afford, what happened in an incident and what to move next.

**Live demo: [toolchain-sre-estate-desk-demo.tanglement.ai](https://toolchain-sre-estate-desk-demo.tanglement.ai)**

All teams, tools, incidents and figures are invented.

![Adoption by business unit above the error budgets of four tools](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/toolchain-sre-estate-desk/docs/main.webp)

## Try it

1. Read the table under "Estate: who is on the paved road". It shows adoption by business unit.
2. Under "SLOs and error budgets", find the artifact registry. Its budget is spent and its alert reads page.
3. Press the button for the registry incident, marked SEV2, and read its timeline and cause.
4. Press **Draft blameless postmortem**. The postmortem appears below the incident.
5. Read the roadmap table and the column **Gate to start**.

## What it does

| Part | What it does |
|---|---|
| Estate | Team and repository counts, adoption shares and a row per business unit |
| SLOs and error budgets | Target, budget left, one-hour and six-hour burn, alert and change policy for four tools |
| Incident handling | Two recorded incidents with timeline, affected units, cause and mitigation |
| Postmortem | A Markdown draft filled from the incident record |
| Roadmap | Four migration waves with team counts, a start condition and the work |

## Why it is built this way

- **The alert uses two windows.** It pages when the one-hour burn is at least 14.4 times and the six-hour burn at least 6. It opens a ticket when both are at least 1 and it does not page. The burn figures are fixed sample values, not measured.
- **The budget sets the change policy.** Below zero it says to freeze risky changes. Under 25 percent it says to slow rollouts. This is advice on the page, and nothing enforces it.
- **The postmortem comes from a template.** It takes the incident's timeline, cause and actions and the tool's budget. No model writes it, and only the two recorded incidents can be drafted.
- **Waves state their start condition.** Each names what should be true first, such as registry budget above 25 percent. The app prints the condition and does not test it.

![The registry incident and its drafted postmortem](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/toolchain-sre-estate-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Seeded teams, tools and incidents]
  A --> R[SLO, estate and roadmap rules]
  R --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its script inline |
| Data | Sample data built in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn estatedesk.api:app --port 8080
```

## Technical details

- **Data:** 48 teams across 8 business units, built from a fixed seed, so each start gives the same figures.
- **Budget:** the target sets how many minutes may fail in a 30-day window. The page shows the share left after the tool's recorded bad minutes.
- **Endpoints:** `/health`, `/api/estate`, `/api/slos`, `/api/incidents`, one incident and its postmortem by id, and `/api/roadmap`.
- **Unknown incident:** both incident routes answer 404.
- **Counts:** waves two to four take their team counts from the sample teams. A team can count twice in wave three.
- **Tests:** the page and health check, the registry alert, team totals, the wave order, the incident, the postmortem and the unknown id.
- **Not included:** real telemetry, paging, ticketing, sign-in or saved changes.
