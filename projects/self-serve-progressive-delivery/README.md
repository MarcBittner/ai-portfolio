# Self-service progressive delivery

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-serve-progressive-delivery.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Engineers, and AI agents working for them, often wait on a platform team to release a change.
This app lets a change go out in small steps, stops it when the new version does worse, and
asks a person when the change wants new access.

**Live demo: [self-serve-progressive-delivery.demo.tanglement.ai](https://self-serve-progressive-delivery.demo.tanglement.ai)**

The services, changes, metrics and logs are invented. Nothing touches a cluster.

![The change queue with a rolled back release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-progressive-delivery/docs/main.webp)

## Try it

1. Open C-101 and press **Ship it**. Checks pass and traffic moves 5, 25, 50 and 100 percent with no approval.
2. Open C-103 and press **Ship it**, then **Ask the model what happened**. It is rolled back at the first step.
3. Open C-102. A column rename blocks it. Press **Apply the suggested fix**, then **Ship it**.
4. Open C-106 and press **Approve** with the prefilled agent name. It is refused. Type your own name, approve and ship.
5. Open C-107 and ship it. Old and new versions fail alike, so it is paused.

## What it does

| Part | What it shows |
|---|---|
| Queue and audit log | Seven changes, their state, and what was done in your session |
| Deploy checks | Tests, database change, probes, memory limits, secrets and safe retries |
| Approval | A named approver for a change that asks for new access |
| Rollout | Error rate and latency for old and new, and restarts of the new one, at each step |
| Generated pipeline | Example GitLab CI, Argo Rollouts and Kargo files as text |

## How the AI is kept honest

- **Code decides, the model words.** Checks, approval and rollout results are plain rules over sample data. The limit: the metrics are simulated, so the rules have not met real traffic.
- **A blocked change does not ship.** A failed check stops the release before the first step. The limit: the suggested fix only changes the sample's facts, not any code.
- **New access needs an approver name.** A name containing agent or bot is refused. The limit: there is no sign-in, so an agent using another name would be accepted.
- **The model's explanation is screened.** An unfinished last sentence is usually cut off. If what remains is very long, states new digits or repeats no telling word from the logs, labelled rule text replaces it. The limit: a wrong cause that passes these tests is shown.

![An approval refused because the name is an agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-progressive-delivery/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  D[Sample services, changes and logs] --> E[Checks, approval, rollout]
  A --> E
  A -->|optional| M[Model gateway]
  M --> C[Explanation check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| State | In memory, one per browser page load |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/self-serve-progressive-delivery
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn shipdesk.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the explanation is rule written.

## Technical details

- **Rollback limits:** the new version's error rate more than 1 point above the old one, p95 latency more than 1.3 times, or more than 2 restarts.
- **Pause:** when the old version's errors are above 3 percent and no rollback limit is passed.
- **Explanations:** up to 15 per session.
- **Privacy:** with a gateway set, the change title, reason and logs are sent to it with a visitor address.
- **Not included:** sign-in, a real pipeline or cluster, or a database.
