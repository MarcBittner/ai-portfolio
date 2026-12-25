# Security findings, fixed so they do not page twice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-vuln-lasting-fix-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that hosts other firms' regulated apps gets a steady stream of security
findings. This app says how soon to fix each one, whether a one-off patch will last or a
new safe default is needed, and what proof an auditor will want.

**Live demo: [platform-vuln-lasting-fix-desk.demo.tanglement.ai](https://platform-vuln-lasting-fix-desk.demo.tanglement.ai)**

The findings are invented, and approving a plan opens no real ticket.

![This week's findings with the checks run by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-vuln-lasting-fix-desk/docs/main.webp)

## Try it

1. **This week's findings** is already selected. Press **Run it**. The exploited flaw in the base image is P1 and is fixed in that image. The open database port becomes a safe default, because it has happened before.
2. Press **Closes the open port by hand, for the third time**. The proposal is rejected, with the reason.
3. Choose **Exploited, and no patch yet**, then press **Run it**. The plan restricts access first, opens an incident and says to tell affected customers.
4. Choose **Nothing urgent and nothing repeating**, then press **Run it**. No change is proposed.

## What it does

| Part of the page | What it does |
|---|---|
| Cases | Four sets of findings from scans, advisories, a penetration test and on-call pages |
| Bad proposals | Hand-made wrong answers, run through the same checks |
| Result | The proposal, checks and fix plan, or the reason no change is proposed |
| Audit | Recent approve and reject decisions |
| Eval | Each case and bad proposal checked against the expected outcome |

Code ranks a finding P1 (2 days) when it is exploited and reachable, P2 (14 days) when
reachable with a score of 7 or higher, P3 (60 days) when reachable or scored 9 or higher,
and otherwise P4 (180 days). It asks for a new default when a finding was seen before or
touches 20 or more customer apps.

## How the AI is kept honest

- **The model must match the code.** A model proposal is used only if each finding's priority and fix kind equal what code computes. The limit: an accepted answer therefore adds no new judgement.
- **The plan is written by code.** It is built from fixed sentences filled with each finding's details, not from the model's words. The limit: the proposal shown is the model's parsed JSON, extra fields included.
- **A failed proposal is set aside.** A missing finding, a wrong value or an unreachable model brings back the code's answer, with the reason. The limit: some broken replies, such as null content, end in a server error instead.
- **A quiet week proposes nothing.** When each finding is P4 and needs only a patch, no plan is made. The limit: the model is not asked either.

![A hand-made bad proposal being rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-vuln-lasting-fix-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules compute the answer]
  A -->|Ask the model first| M[Chat completions endpoint]
  R --> V[Checks]
  M --> V
  V --> P[Fix plan from templates]
  P --> D[Person approves or rejects]
  D --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. Cases are in the code, decisions in memory |
| AI | Optional. A chat completions endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Model use:** only after **Ask the model first**. The findings and the two rules go to the configured endpoint, with a visitor address: the forwarded one if sent, otherwise the caller's. When a proposal is read, the page names the model tier.
- **Privacy:** there is no sign-in. The audit list is shared by visitors to one server.
- **Data:** kept in memory and lost on restart. The audit view shows the last 50 decisions.
- **Limits:** the findings are supplied. The app runs no scanner and changes no cloud account. The recertification date in the plan is fictional.
- **Tests:** they include the bad proposals, model replies and several web routes. Not each rule threshold is pinned by a test, and they say nothing about real findings.
