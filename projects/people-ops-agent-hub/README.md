# People Ops Agent Hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://people-ops-agent-hub-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A small People team copies the same facts between a hiring tool, a training tool and a time-off
tool. This app keeps one record and puts four helpers on it: CV screening, time-off cover,
onboarding reminders and a check for stale records. It also compares two versions of the screening
rules with past hiring decisions and says whether the newer one is good enough to take over.

**Live demo: [people-ops-agent-hub-demo.tanglement.ai](https://people-ops-agent-hub-demo.tanglement.ai)**

All people, CVs and decisions are invented. Messages are written to a list on the page and are not sent.

![The main screen with the webhook, the agents and their results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/people-ops-agent-hub/docs/main.webp)

## Try it

1. Press **Send "offer accepted"**. The hired candidate becomes an employee and five steps are listed. Press **Send it again (duplicate)**: no steps run.
2. In the candidate list pick the one marked "(10y)", choose `screen-v1` and press **Screen**: advance is true. Choose `screen-v2` and press it again: advance is false, with a flag that no measurable outcome is stated.
3. Leave the preset employee and dates and press **Request**. The answer is "escalate", since nobody in that skill group can cover those days.
4. Under the MCP heading, call `okr_dashboard` as `leadership`: totals come back. Then call `list_candidates`: refused. As `people_ops` the rows appear, with salary expectations.
5. Press **Compare screen-v1 to screen-v2**. A table shows how often each version agrees with the real decision, and whether the upgrade is allowed.

## What it does

| Part | What it does |
|---|---|
| Offer accepted | One webhook creates the employee record, the onboarding plan, five simulated messages and the first two reminders |
| CV screening | Scores a candidate for one role and flags what to check |
| Time off | Looks at each day for a teammate who can cover, then approves or escalates |
| Onboarding reminders | Sends the reminders that are due by the app's fixed date |
| Outdated or incomplete records | Lists old, missing or mismatched fields, each with a proposed fix |
| People data through MCP | Four tools; three of them answer by role, the totals are the same for everyone |
| Outbox and audit | The simulated messages, and who did what |

## How the AI is kept honest

- **The model does not decide who advances.** Rules set the score and the advance flag. With **ask the model too**, a model's score is shown beside them with the gap. Limit: the reader still sees the model's score.
- **A model reply that claims a skill missing from the CV is thrown out.** The reply must contain a JSON object with a whole-number score from 0 to 100, and each skill in its skills list must be on the CV. Limit: the free-text reason is not checked, so a false sentence there is shown.
- **It works without a model.** With no gateway set, or when the gateway only has its offline answer, the rules answer and the page says so. Limit: only screening asks a model.
- **A worse screening version gets a clear no.** The comparison looks at ranking, agreement and wrongly advanced candidates on 12 decided cases. Limit: nothing in the app stops a worse version from being used. It scores the rules, not the model, on invented cases.
- **Leadership sees totals, not people.** Row-level tools refuse that role, and the refusal is written to the audit list. Limit: the role comes from the `x-role` header, which a caller can set freely.

![The parts for screening, time off, reminders and data access](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/people-ops-agent-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  M[MCP client] -->|x-role header| A
  A --> G[Four agents: rules]
  G --> S[(Shared record in memory)]
  G -->|optional, screening only| L[Model gateway]
  L --> V[Reply check] --> G
  A --> E[Version comparison] --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Agents | Plain Python rules in `agents.py` |
| AI | Optional gateway at `LLM_GATEWAY_URL`, called with the Python standard library |
| Data access | MCP over JSON-RPC at `/mcp` |
| Page | One static HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/people-ops-agent-hub
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/python -m peopleops.evaluate
.venv/bin/uvicorn peopleops.api:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in. All visitors share one record in memory, and **Reset demo data** or a restart restores it. When a gateway is set, the CV facts and the visitor's address are sent to it, without the candidate's name.
- **Data:** 12 candidates, nine employees and a fixed "today" of 2026-12-14, all in `data.py`.
- **Version gate:** `evaluate.py` exits with an error if the comparison stops pointing the expected way.
- **Webhook:** repeats are recognised by event id. A new event id for the same candidate creates a second employee.
- **Time off:** a teammate counts as cover if not on leave and at least 30 days in the job.
- **Tests:** 23 test functions, including rejected model replies through a stand-in gateway.
- **Not included:** real hiring, training, calendar or chat systems.
