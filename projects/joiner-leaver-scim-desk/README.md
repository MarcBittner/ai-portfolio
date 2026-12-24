# Joiner-Leaver SCIM Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://joiner-leaver-scim-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone joins, leaves or changes team, a small IT team has to change several apps and a
Mac, then prove to an auditor that no access was missed. This desk does it from one HR event,
finishes what it can when an app is down, and lists five kinds of mismatch that remain.

**Live demo: [joiner-leaver-scim-desk-demo.tanglement.dev](https://joiner-leaver-scim-desk-demo.tanglement.dev)**

All people and accounts are invented, and the apps are simulated in code.

![HR events, the access review and the accounts of each person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/joiner-leaver-scim-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Access review** shows 5 open findings, including a person who left but still has Slack.
2. Tick **Jira is down** and press **Marcus Lee leaves**. The other systems are done, the Jira rows read **Not done**, and the **Note for People Ops** names Jira as not finished.
3. Untick **Jira is down** and press **Retry what is left**. Two Jira changes are sent, and no others.
4. Press **New hire: Dana Reyes** twice. The first press creates accounts, adds groups and sets up a Mac. The second sends nothing.
5. Press **Fix** beside a finding, then **Download evidence (CSV)**. The file lists the open findings and the changes made.

## What it does

| Part | What it does |
|---|---|
| HR events | Sample joiner, leaver and team-change events, a forged event, and two switches that simulate faults |
| Note for People Ops | Says what was applied and which systems are not finished |
| Access review | Compares the HR roster with each app and Mac, and ties each finding to a SOC 2 criterion |
| People, accounts and Macs | HR status, accounts, groups and Mac for each person |
| Download evidence (CSV) | Open findings and recorded changes in one file |

## How the AI is kept honest

- **The model only words the note.** Code plans and applies the changes first. The model then gets the name, the event, the number of changes applied and the systems that failed. Retries and review fixes use no model and get no note.
- **A note that leaves out a failure is thrown away.** The text must contain the employee's first name and the name of each failed system, or a template is used. The check looks for names, not meaning: "Jira is finished" got through.
- **It works without a model.** With no gateway set, or one that does not answer, a template writes the note, and the line under it says so. The template is plain: it gives a count and the failed systems, not each change.
- **The plan comes from what the apps hold now.** A repeated event sends only what is left. For an active person, the plan does not check whether an account is closed or the Mac is locked. So a rehire gets groups back, but the accounts stay closed and the Mac stays locked. The access review does not list this.

![The note for People Ops, with the changes that were not finished](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/joiner-leaver-scim-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[HR event] --> S[Signature check] --> P[Plan: HR record against apps]
  P --> A[Simulated SCIM apps and Mac management]
  P --> N[Note for People Ops]
  G[Optional chat gateway] --> N
  A --> R[Access review] --> E[Evidence CSV]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one HTML page |
| Directories | SCIM 2.0 style user API and Mac management, simulated in `directory.py` |
| AI | A chat gateway set with `LLM_GATEWAY_URL`, or a template without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/joiner-leaver-scim-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn jlsync.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Signed events:** `/webhooks/hris` checks an HMAC-SHA256 signature in the `x-signature` header, with `HRIS_WEBHOOK_SECRET` as the key. A wrong one gets a 401 and changes nothing. Without that variable the server makes a random key, so only the sample buttons send valid events.
- **Failures:** a leaver is cut at Google Workspace first. After a failed call, the later steps for that system are skipped and the other systems go on. A 429 is tried up to three times, with no pause.
- **Gateway:** the request carries no key and no model name, so the gateway must choose the model.
- **Privacy:** state is in memory, shared by visitors, and cleared by a reset or restart. With a gateway set, the employee's name and the visitor's network address are sent to it.
- **Limits:** the roster holds up to 50 people, and the last 50 runs are kept. The retry, fix and fault buttons ask for no sign-in.
- **Tests:** cover joiner, leaver and team change, repeated and forged events, an outage with retry, rate limits, review fixes and the note check.
- **Not included:** real app connections, sign-in, a database.
