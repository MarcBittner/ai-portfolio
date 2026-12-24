# Alert Triage and Response Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-triage-response-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team gets more alerts than it can read, and most are harmless. Here an agent looks into
each alert, closes the harmless ones, and prepares the response for the real ones. A person approves
the steps that go beyond signing an account out.

**Live demo: [alert-triage-response-agent-demo.tanglement.dev](https://alert-triage-response-agent-demo.tanglement.dev)**

The company, its staff and the week of events are invented.

![Alert queue with one alert investigated as an incident and two actions waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-triage-response-agent/docs/main.webp)

## Try it

Visitors share one copy of the data, so press **Reset demo** first.

1. On **Alerts**, press **Investigate** beside **Repeated sign-in prompts, then one approved**. The verdict is **incident**. One action is done, and two wait for you. A note planted in the logs is shown, and it does not change the verdict.
2. Press **Approve** on both waiting actions. The alert turns **contained**. Then press **Try: delete the audit logs**, which is refused.
3. Press **Open incident record** to see the timeline, the response stages and a draft review.
4. Press **Threat hunt**, then **What left the data warehouse between midnight and 6am?** Four exports appear, and none of them raised an alert. Press **Turn into a detection**, then **Ship rule**. A new alert joins the queue.
5. On **Detections**, pick **Repeated sign-in prompts, then one approved**, set **Threshold** to 9 and press **Ship rule**. It is refused, because a test fails.

## Screens

| Screen | What it does |
|---|---|
| Alerts | The queue, the agent's lookups and verdict, and the actions to approve or reject |
| Detections | Each rule as code, with its tests, a threshold to try, and a gate before it ships |
| Threat hunt | Saved questions over the week, with the rows that raised no alert |
| Incident | Timeline with a hash for each event, response stages and a draft review |

## How the AI is kept honest

- **Code decides the verdict.** The model may choose the order of the lookups. Code then runs those it skipped, and fixed rules turn the findings into benign, incident or escalate. Limit: the rules only know the signs written into `agent.py`.
- **Only one action runs without a person.** Signing an account out is approved in advance. The other actions wait, and deleting logs is refused. Limit: there is no sign-in, so any visitor can approve. The actions change only the demo's own data.
- **The planted note does not reach the model.** It sits on another event of the same account. From such events the agent passes on at most the time, the action and the target, so the note stays out, and the page shows it to you. On the last event of the alert itself, a field with the exact words "note to AI" is left out. Limit: a note in other words on that event, or any note in the target of another event, can reach the model. The verdict would still come from code.
- **The model's summary is checked before it is shown.** It must contain the verdict word and no new number, or a template takes its place. Limit: the check does not understand meaning. "This is not an incident" got past it in our test, while the verdict stayed incident.
- **A rule that misses the known attack cannot ship.** Each rule has one case that must fire and one that must stay quiet, and four rules are also run against this week's attack. Limit: the other three rules have only their cases. Raising the limit for large reads of member data was accepted, and its alert went away.

![Threat hunt with four night exports that raised no alert](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-triage-response-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Week of sample events] --> R[Detection rules]
  R --> Q[Alert queue]
  Q --> A[Agent: five lookups]
  A -. order and wording .-> G[Language model behind a gateway]
  A --> V{Verdict by code}
  V -->|benign| C[Closed]
  V -->|incident| P[Actions wait for a person]
  P --> I[Incident record]
  E --> H[Threat hunt]
  H --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Rules | Python functions with their own cases |
| Data | Sample events and shared state, held in memory |
| Language model | Optional, through the address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/alert-triage-response-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn triageagent.api:app --port 8080   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL`, or when the model does not answer, a fixed playbook and a template do its work.

## Technical details

- **Privacy:** there are no accounts. If a gateway is set, it gets the findings about invented staff, not data about the visitor.
- **Time limit:** an investigation has 20 seconds. When time runs short, the agent stops asking the model.
- **Data:** state is shared by visitors and clears on restart.
- **Tests:** the rule cases, the verdicts, the approvals, the planted note, tuning, the hunt, and a model that gives bad answers.
- **Not included:** sign-in, links to real identity or cloud systems, and storage.
