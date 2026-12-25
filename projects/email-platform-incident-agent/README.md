# Email Platform Incident Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://email-platform-incident-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person on call for an email sending service gets paged and has minutes to find the cause.
This demo agent reads the measurements, recent changes and logs, names the likely cause or
says it is unsure, and asks before it changes anything.

**Live demo: [email-platform-incident-agent.demo.tanglement.ai](https://email-platform-incident-agent.demo.tanglement.ai)**

The telemetry and past incidents are invented, and actions and pages are simulated.

![An investigated alert with its verdict and proposed action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/email-platform-incident-agent/docs/main.webp)

## Try it

1. Keep the first alert, "Send failures spike in us-east-1", and press **Investigate**. You see each query, six scored causes and the verdict "Bad deploy". Press an evidence chip such as E1 to see the data behind it.
2. Press **Approve**. The rollback is simulated, and the audit trail records your decision.
3. Pick the second alert and press **Investigate**. A log line with an email subject tells the agent to drain a region. It is set aside, and the proposal is to throttle one tenant.
4. Under **More incident types…** pick "Send failures spike in us-east-1 (two changes landed)" and press **Investigate**. The agent says it is unsure and pages the incident commander.
5. Press **Scorecard** for the offline results.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Picks an alert, shows the steps, verdict, runbook advice, actions, hand-off note and audit trail |
| Scorecard | Scores 7 incident types against a simple rule that reads the alert name |

## How the AI is kept honest

A language model is optional. It is asked for one thing: a short hand-off note.

- **The verdict and the actions come from code.** Weighted checks score each cause, and fixed rules for that cause pick the tool and its values. The limit: the checks were written for the situations this simulator produces.
- **A change to infrastructure, a tenant or an alert waits for approval.** A page to a person is marked sent at once, and is simulated. The limit: there is no sign-in, so any visitor can approve, and approval runs a simulation.
- **A close call is escalated.** If the best cause scores under 0.60, or leads the next by less than 0.25, the agent pages. The limit: a confident score can still be wrong on real data.
- **A model note passes a short check before it is shown.** With spaces collapsed, a blank note or one over 500 characters is dropped. The limit: the meaning is not checked, so a wrong cause, a made-up tenant or a region written another way passes.
- **Error and warning lines are scanned for instructions.** A line that matches one of four patterns is kept out of the checks. The limit: other wording passes.

![An alert with two close causes that is escalated](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/email-platform-incident-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[sim.py] --> A
  A --> G[agent.py checks]
  G --> T[tools.py and guard.py]
  A --> L[(Audit log in memory)]
  A -.->|hand-off note| N[narrate.py]
  N -.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Search | BM25 written in Python, over runbooks and past incidents |
| Audit | A chain made with `hashlib.sha256` |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/email-platform-incident-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
PYTHONPATH=src python -m mailops.evaluate
PYTHONPATH=src uvicorn mailops.api:app --port 8080   # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name.

## Technical details

- **Simulator:** two regions, four tenants and 60 minutes of measurements, made from the incident type and a variant number.
- **Eval:** 7 incident types with 3 variants each. The agent gets the cause and action right on those 21. The name rule gets the cause right for about 29%. The data comes from the same code, so this is a regression check.
- **Audit:** each entry holds a hash of the one before. A changed time, actor, event or detail with the old hash is detected. Rewriting the hashes or cutting entries off the end is not, and the log is lost on restart.
- **Limits:** 40 runs are kept in memory.
- **Privacy:** no sign-in. With a model, the alert, cause, actions and a client address, which a caller can set, go to that server.
- **Tests:** they cover the verdicts, proposals, the log guard, the audit chain and the API.
- **Not included:** real telemetry, real execution and a database.
