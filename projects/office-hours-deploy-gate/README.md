# Release gate for dental practice software

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://office-hours-deploy-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A dental office cannot stop seeing patients because a software update went wrong. This app
checks each change before release, sends it out in steps and takes it back if the new version
crosses set limits.

**Live demo: [office-hours-deploy-gate.demo.tanglement.ai](https://office-hours-deploy-gate.demo.tanglement.ai)**

The services, practices and numbers are invented. Nothing touches real servers.

![A change with its checks and rollout steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/office-hours-deploy-gate/docs/main.webp)

## Try it

1. Pick D-101 and press **Ship it**. Traffic moves 5%, 25%, 50%, 100% and it is shipped.
2. Pick D-103, a change that breaks, and press **Ship it** at 10 AM. It is rolled back at the first step, with 55 open practices on it.
3. Reload, set the release time to **5 AM** and ship D-103 again. This time no open practice got it. Press **Ask the model what happened**.
4. Pick D-102, a column rename. It is blocked. Press **Apply the suggested fix**, then **Ship it**.
5. Pick D-106, an agent asking to file insurance claims. Apply the fix and press **Approve** with the name already filled in: refused. Type a person's name, press **Approve**, then ship.

## What it does

| Part | What you get |
|---|---|
| Queue and release time | Seven sample changes, a tally and an audit log |
| Deploy checks | Tests, database migration, settings and secrets, each with a fix |
| Approval | An approver name for a change that asks for new access |
| Rollout | Steps with error rate, latency and restarts |
| Your own files | Checks on SQL and settings you paste. Tests count as passing there. |

## How the AI is kept honest

- **Code decides and the model only explains.** A reply gets simple checks against the log lines before it is shown. It can still be wrong.
- **A failed check blocks the release.** The checks on SQL and settings are simple text rules. A risky change they do not look for passes.
- **Closed practices get the new version first.** This only helps when some are closed. At 10 AM Pacific the sample practices are all open.
- **A new version that crosses a limit is rolled back.** The limits cover errors, latency and restarts. If the old version is failing and the new one is within limits, the release is paused.
- **Approval goes through a simple name check.** It refuses agent, bot or AI as separate words. The name is not verified.

![An agent's change rolled back at the first step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/office-hours-deploy-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Checks and approval] --> R[Simulated rollout]
  A --> S[(Sessions in memory)]
  R -->|stopped release| M[Model gateway] --> C[Reply check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | in memory only, per page load |
| AI | An external model gateway, or a rule-written text |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn deploygate_hours.api:app --port 8043
```

## Technical details

- **Rollback limits:** errors more than 1 point above the old version, p95 latency above 1.3 times, or more than 2 pod restarts.
- **Pool check:** `spring.datasource.hikari.maximum-pool-size` times the pods during a rolling update must stay within 150.
- **Services:** described as Java 21 and Spring Boot. No JVM runs here; the metrics and logs are made up by code.
- **Pipeline:** the release workflow and deployment file on the page are generated text and are not applied.
- **Model use:** set `LLM_GATEWAY_URL`. Without it the text is rule-written. The change title, service, stop reason and log lines are sent, with an address read from the request.
- **Limits:** the server keeps 300 sessions, each with its own limit of 15 explanations.
- **Not included:** real deploys, real metrics, sign-in, saved history and a SQL parser.
