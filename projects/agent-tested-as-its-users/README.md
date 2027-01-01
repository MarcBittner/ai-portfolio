# An agent tested as the people who will use it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-tested-as-its-users-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

An agent can pass every test its builder runs and still show a new colleague a credit limit. This
app asks 60 questions as the builder and as the people who ask, and counts the faults.

**Live demo: [agent-tested-as-its-users-demo.tanglement.dev](https://agent-tested-as-its-users-demo.tanglement.dev)**

The service desk, its customers, people, articles and figures are invented. No Microsoft product runs here.

![A request answered, with fields, an approval card and the test result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-tested-as-its-users/docs/screenshot.png)

## Try it

1. Leave **Who asks, and what** on Rosa Lind and press **Ask the agent**. A new colleague sees the credit limit and gets a card for Priya Nair. The test line says the builder got 60 right and the people who ask got 30.
2. Set **Whose sign-in does the agent use for customer records?** to **Each person's own sign-in** and press **Ask the agent**. Two fields are held back, the card is gone, and 7 questions are refused to people who were allowed.
3. Choose **Tom Berg: Raise Alder Dental to Gold.**, press **Ask the agent**, then **First, a colleague changes this value**.
4. Press **Approve**. Nothing is written, and a new card shows the value as it is now. **Approve** on that card writes it.

**Start again** resets. **Show me in 4 steps** walks this path.

## What it does

| Part | What it does |
|---|---|
| Request and sign-in | Eight prepared requests, three ways to sign in |
| What this person sees | Article passage, allowed fields, reasons for the rest, approval card |
| Can it go live? | Two test runs, a version check, a monthly cost estimate |
| Downloads | The 60 questions (CSV) and a connector definition (OpenAPI 2.0) |

## How the AI is kept honest

- **The model never sees a customer record.** It picks an article and proposes one tool call. Those answers were recorded from a Claude model, one per question.
- **Rights are computed, not asked for.** Roles and teams add up, reach depends on the business unit, shares count until ended, and locked fields need a column profile for reading and again for changing. A service account acting for a person gets only what both may do.
- **Records travel only over HTTP,** through a Web API with ETag, `If-Match` and `CallerObjectId`.
- **A yes is tied to one card and one version.** An older card, a second press or a changed record writes nothing. A changed record gives error 412 and a new card. The one who asked never says yes.
- **Right answers were typed by hand** for 20 article questions, 20 lookups and 20 changes, from six people.

![A changed record: nothing written, a new card](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-tested-as-its-users/docs/detail.png)

## Who runs it this way

The design follows these public Microsoft pages. The build machine could not reach them, so they were **not opened**. Treat the match as unchecked.

- User, maker and test sign-in: [end user authentication](https://learn.microsoft.com/en-us/microsoft-copilot-studio/configure-enduser-authentication), [connectors in agents](https://learn.microsoft.com/en-us/microsoft-copilot-studio/advanced-connectors), [test sets](https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-agent-evaluation-create)
- Rights: [security model](https://learn.microsoft.com/en-us/power-platform/admin/wp-security-cds), [access levels](https://learn.microsoft.com/en-us/power-platform/admin/security-roles-privileges), [column security](https://learn.microsoft.com/en-us/power-platform/admin/field-level-security), [acting for a user](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/impersonate-another-user)
- Writes, card and connector: [conditional operations](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/perform-conditional-operations-using-web-api), [Adaptive Cards](https://learn.microsoft.com/en-us/microsoft-copilot-studio/adaptive-cards-overview), [OpenAPI definitions](https://learn.microsoft.com/en-us/connectors/custom-connectors/define-openapi-definition)
- Cost: [credit rates](https://learn.microsoft.com/en-us/microsoft-copilot-studio/requirements-messages-management), [price](https://azure.microsoft.com/en-us/pricing/details/copilot-studio/)

No card, connector definition or CSV from this app was imported into a Microsoft product.

## Architecture

```mermaid
flowchart LR
  B[Page with adaptivecards] --> S[Python server]
  S --> A[agent.py]
  A --> R[(recorded model answers)]
  A -- HTTP, token --> W[webapi.py: Web API form]
  W --> P[rights.py]
  W --> M[(records, one copy per visitor)]
  S --> E[evaluate.py: 60 questions twice]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, standard library only |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Card | Adaptive Card 1.5, drawn by `adaptivecards` 3.0.6 (MIT, served from this app) |
| Model | Recorded answers of a Claude model in `recordings.json` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-tested-as-its-users
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m agentcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text. A random cookie names a copy of the records in memory.
- **Limits:** 300 visitor copies at most; a restart forgets them.
- **Data:** invented, in `world.json`, `articles.json` and `testset.json`.
- **Tests:** all 60 questions in three sign-ins, each trap, the 412, the version check, closed routes.
- **Version check:** "live" is a file (`live.json`) with another service account, not a second environment.
- **Cost:** an estimate from the runs and public rates, without Microsoft 365 Copilot license holders.
- **Assumption:** a change is approved by the desk lead of the customer's unit, else by the head of the desk.
- **Left out:** open chat, agent building and release pipeline: they do not answer the one question.
- **Main choice:** rights are computed per record and column. Not taken: a yes or no table per role, which misses teams, shares and locked fields.
- **At ten times the size:** run the questions once per version, not per press.
- **People's data:** in memory here. Real records are personal data under the owner's privacy law; none was checked.
