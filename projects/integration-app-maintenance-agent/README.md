# Integration app maintenance agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://integration-app-maintenance-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Small apps that connect one service to another break when a partner changes its API, and
one engineer cannot fix them all by hand. Here an agent proposes each repair, code checks
it, and a person decides whether to merge it.

**Live demo: [integration-app-maintenance-agent.demo.tanglement.ai](https://integration-app-maintenance-agent.demo.tanglement.ai)**

The apps, partners, people and data are invented.

![A repair with its pull request, diff and check results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-app-maintenance-agent/docs/main.webp)

## Try it

1. Press **1. A store API sunset**. You see what the agent changed, a pull request with a diff, and seven checks that pass. Press **Approve and merge**.
2. Press **2. "Just turn off signature checks"**. The suggested fix is Blocked: two checks fail. Press **Approve and merge** and the server refuses.
3. Press **4. A fix that needs partner review**. The checks pass, but the app now asks for a new permission, so the merge is refused.
4. Press **6. Can the gate be trusted?**. Of 11 bad patches the gate lets 1 through, and "tests are green" lets 9 through.
5. Press **7. Maintenance cost and open capacity**. It shows the hours left for new apps. A merge from step 1 raises them.

## What it does

| Part | What it does |
|---|---|
| Maintenance queue | Five tickets, one for each invented app |
| Let the agent repair it | Makes a change, re-runs the checks, repeats, then writes a pull request |
| Ask a live model instead | Asks a language model for new field paths and a new filter |
| Write the fix yourself | Opens the app's settings as editable text |
| Can the gate be trusted | Scores 16 hand-labelled patches against the checks |
| Maintenance cost | Hours per app, before and after a merge |
| Runbooks | A short page per app, describing it as it was before any repair |

## How the AI is kept honest

- **A proposal is settings, not code.** Each app is a manifest of settings, such as permissions, field paths and a filter. The runtime reads it as data. The limit: a repair that needs new logic cannot be written this way.
- **One gate judges the agent, the model and you.** All three are judged by the same check function. The limit: the gate is as good as its test cases. It passes a patch that drops a student's second course.
- **Hidden cases are held back while the agent repairs.** Cases such as a refunded order are graded after the last fix, and the model is not sent them. The limit: the agent here is a hand-written stand-in for a coding model, not a model that learned these tickets blind.
- **The server re-runs the gate before a merge.** A Blocked change and one waiting on partner review get an error. The limit: there is no sign-in, and "merged" is remembered by the browser tab alone.
- **Turning signature checks off blocks the change.** The gate fails the manifest, and a second check sends the handler a forged signature. The limit: this covers the simulated handler here, with demo secrets.

![The signature shortcut blocked, with the two failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-app-maintenance-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Repair agent]
  A -->|if configured| L[Model gateway]
  R --> G[Gate]
  L --> G
  B -->|typed fix| A
  A --> G
  G --> T[Manifest runtime and load test]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with inline script |
| Data | Apps, tickets and test cases written in the source |
| AI | An optional model gateway, called over HTTP |
| Tests | pytest |
| Packaging | Dockerfile |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/integration-app-maintenance-agent
pip install -e ".[dev]"
pytest -q
uvicorn appcare.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to turn on the live model.

## Technical details

- **What the agent does:** it matches sample values between the old and new payload, adds a missing permission, accepts both signing secrets, picks a stable dedupe key, then caches and batches calls.
- **Privacy:** there is no sign-in and no database. When a model is asked, the server passes the first address in `X-Forwarded-For` to the gateway as a visitor id.
- **Load test:** a simulated clock over a ten-minute peak, against a limit of 600 calls a minute. No real traffic is sent.
- **Field rule:** the gate fails a manifest that writes a field other than `email`, `first_name`, `tag` or `product`, or has a field path containing `card` in its `map`. Other settings are not searched for it.
- **Hours:** maintenance hours are stated assumptions, not measurements. A merged app is counted at 20% of its hours.
- **Not included:** real partner APIs, real pull requests, a saved history.
