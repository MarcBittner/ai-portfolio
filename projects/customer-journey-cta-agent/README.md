# Customer journey CTA agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://journey-cta-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A customer success team keeps its picture of each customer in five places: CRM, support,
training, the success platform and the onboarding tool. This demo joins them into one
account view. An agent reads it, works out whether a Call to Action is due and shows the records
behind a proposed one, and a person approves before it is sent.

**Live demo: [journey-cta-agent.demo.tanglement.ai](https://journey-cta-agent.demo.tanglement.ai)**

All data is invented. Gainsight and Salesforce are stand-ins inside the app.

![The accounts list beside an agent run with a proposed Call to Action](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-journey-cta-agent/docs/main.webp)

## Try it

1. Press **Reset sample data**. Six accounts appear, soonest renewal first. Harbor Point Clinics is marked **stale**.
2. Press **Run agent** on Juniper Dental Partners. You see each source it read and a High priority Risk CTA with record ids.
3. Tick **Simulate Salesforce outage** and press **Approve and send**. The Gainsight CTA is sent and the Salesforce Task is not. Press **Retry** and the Task is sent.
4. Press **Run agent** on Harbor Point Clinics. It is held because its health score is 8 days old. Press **Re-sync Gainsight** to get an Adoption CTA.
5. Press **Run agent** on Northwind Logistics. It also reads the onboarding plan and proposes an Onboarding CTA for the stuck step.

## What it does

| Part | What it does |
|---|---|
| Accounts | Stage, yearly value, days to renewal, health score, open cases and the latest CTA |
| Agent run | The sources read and why, then a hold or a decision, with a summary and both payloads for a proposed CTA |
| Calls to Action | Owner, due date, status and the ids returned by the stand-ins |
| Source feeds | Records matched per source, and records that match no account |

## How the AI is kept honest

- **Rules choose the action.** The type, priority and playbook come from code, so the model has no say in them.
- **A model only rewords the summary.** A reply that is an empty string, is over 600 characters once trimmed, holds an @ sign or has a run of digits not in the facts is replaced by the template. The limit: a wrong name passes, and so does a number written in words, moved to the wrong fact or joined from known numbers by punctuation.
- **An old health score stops the run.** A scorecard synced more than 48 hours ago proposes nothing. The limit: the age of the other sources is not checked.
- **Unmatched records are set aside.** A record that matches no account is listed, not guessed onto one.
- **A person approves before sending.** A retry sends the targets that are still missing for that CTA. The limit: there is no sign-in.

![A CTA sent to Gainsight while the Salesforce task waits for a retry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-journey-cta-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  S[sources.py: five invented feeds] --> P[pipeline.py: match and quarantine]
  A --> P
  P --> D[(SQLite in memory)]
  A --> G[agent.py: read, decide, propose]
  G --> D
  G --> L[llm.py: optional rewording]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory |
| Model | Optional, through a chat completions endpoint |
| Page | One HTML file with its own inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/customer-journey-cta-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn journeycta.api:app --port 8080
```

Then open port 8080. Set `LLM_GATEWAY_URL` to have a model reword summaries.

## Technical details

- **Matching:** health scores are matched by Salesforce id, and support, training and onboarding records by web or email domain.
- **Reading:** past a fresh scorecard, the agent reads the onboarding plan for accounts in onboarding, and training records when seat use is under half or renewal is within 90 days.
- **Sending:** each CTA has a key made from the account, type and evidence, and a target is recorded once for a key.
- **Stand-ins:** **Re-sync Gainsight** stamps the invented scorecard as synced now.
- **State:** shared by everyone on the page. **Reset sample data** or a restart clears it.
- **API:** described at `/docs`.
- **Not included:** real Gainsight, Salesforce or onboarding connectors, lasting storage.
