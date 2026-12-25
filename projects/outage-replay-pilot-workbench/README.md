# Replay an outage and check what the agent cites

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outage-replay-pilot-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team weighing a root-cause tool wants to see whether it can be believed, and what it needs
to read. This app replays an outage, shows the evidence behind each finding and turns the
customer's tool list into a pilot plan.

**Live demo: [outage-replay-pilot-workbench.demo.tanglement.ai](https://outage-replay-pilot-workbench.demo.tanglement.ai)**

The outages, logs and customer profiles are invented.

![A replay naming the cause with its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outage-replay-pilot-workbench/docs/main.webp)

## Try it

1. Open the page. An outage after a release is already selected. Press **Play replay**. It names the release as the cause at the alert and at later points, with log and trace ids you can check.
2. Press **Write the RCA**. A model drafts the write-up, or the label says why the built text is shown instead.
3. Press **Marketplace on a log platform**, pick **Payments cannot reach the database** and press **Play replay**. It abstains and says which change feeds are not connected.
4. Open **Pilot plan** and press **Build pilot plan**, then **Draft the follow-up note**.
5. Open **Eval** to see the scores and what happens when one signal is removed.

## Screens

| Screen | What it does |
|---|---|
| Replay | Outage and profile pickers, the timeline, candidate causes, evidence and a scorecard |
| Pilot plan | Connectors, which incident classes the profile can diagnose, success criteria, a four week plan and a checklist |
| Eval | Accuracy on the seeded outages, with a table that drops one signal at a time |

## How the AI is kept honest

- **Code decides which change is the cause.** A change is a candidate when a new error pattern appears within five minutes after it, nearby in the service graph, sharing a word with the change other than common words and most service names. Limit: word matching is simple, and real incidents would need more.
- **It can abstain.** It names no cause when the best score is low or a second change scores close. Limit: a wrong change that matches the errors well enough would still be named.
- **The model's write-up is checked before it shows.** A draft without the causing change, or with a capital-letter id in brackets that it was not given, or a new number that starts with a digit and stands alone, is set aside for the built text. Limit: other forms of id or number, 2, 3 and wrong wording can pass.
- **Missing signals are shown.** The pilot plan lists the incident classes a profile cannot diagnose and the feed each one lacks. Limit: it knows only the classes seeded here.

![The pilot plan showing coverage gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outage-replay-pilot-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Seeded outages] --> N[Analysis and grading]
  A --> P[Pilot scope from tool list] --> N
  N --> C[Draft checks]
  A -->|optional| G[Model gateway] --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Page | One static HTML page with its own script |
| Data | Generated from seeds, with no database |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/outage-replay-pilot-workbench
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
PYTHONPATH=src .venv/bin/python -m replay.evaluate
PYTHONPATH=src .venv/bin/uvicorn replay.api:app --port 8032
```

## Technical details

- **Outages:** four scenarios of thirty minutes each. The fault starts between minutes ten and fourteen, and the alert follows three minutes later. One scenario has no cause.
- **Gate:** at least 0.95 correct, at least 0.8 for evidence recall and precision, and no wrong cause. It runs on 32 seeded outages.
- **What the score means:** the outages and the analysis were written together, so it shows consistency, not accuracy on real systems.
- **Manual times:** the minutes shown for manual diagnosis are part of the invented story.
- **Model input:** the finding and its evidence lines, or pilot items, go to the gateway with your network address.
- **Not included:** no live connectors. The pilot plan describes them.
