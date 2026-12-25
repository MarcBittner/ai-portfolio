# Endpoint agent case desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-agent-case-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support desk gets cases from IT providers: a server shows offline, an upgrade breaks, a
machine crawls. This app reads the device's log lines, names a likely cause when a rule
matches, shows matching log lines, and points out a fault that several providers share.

**Live demo: [endpoint-agent-case-desk-demo.tanglement.dev](https://endpoint-agent-case-desk-demo.tanglement.dev)**

All partners, cases and logs are invented.

![The case queue beside a diagnosed case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-agent-case-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The queue lists nine cases, urgent first, and a banner says the same fault hit 3 partners.
2. Click case C-1041, then **Run diagnosis**. You see that security software quarantined the monitoring agent, the log line that shows it, two commands to run and three fix steps.
3. Press **Draft partner reply**. A draft email appears, with a line saying who wrote it: a model or the standard template. The app does not send it.
4. Type what you did in **Result and how you checked it**, press **Resolve case**, then **Write knowledge article**. The article appears under the case and under **Knowledge base drafts**.
5. Click case C-1042, press **Run diagnosis**, then **Escalate to development**. A defect report counts 3 partners and lists their cases and the matching log lines.

## What it does

| Part | What it does |
|---|---|
| Case queue | Sorts open cases by priority and age, and tags those that need attention |
| Pick a case | Shows the log, the diagnosis, the draft reply, escalation and closing |
| Check your own log lines | Runs the same rules on text you paste |
| Knowledge base drafts | Articles written from resolved cases |
| Same fault at 3 partners | Appears when one rule matches cases from 3 or more partners |

## How the AI is kept honest

- **The model does not choose the diagnosis.** Six fixed rules and a stopped-service fallback match log lines and quote up to three per pattern. A rule matches words, so a Bitdefender line saying it "did not quarantine" RmmAgent.exe still matches. The email a model drafts is not compared with the diagnosis.
- **A model draft is checked before you see it.** It must contain the device's short name, such as FS01, and a word such as approve or confirm. It is dropped for a few patterns: phrases such as "is fixed", and some command forms such as `Get-Service`. The check is narrow: "was fixed" gets through.
- **A template stands in when the model is missing.** With no endpoint set, a refused connection or a draft that fails the check, the app writes a standard email and says so. Some faults, such as a malformed endpoint address or a reply that is cut off or oddly shaped, can still cause a server error.
- **Closing needs a named cause and a written result.** The server refuses a case with no finding, or a result under 20 characters. It does not judge whether the text is true, and the fallback "service is stopped" counts as a finding.

![A defect report that gathers the same fault from three partners](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-agent-case-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Case desk in memory]
  A -->|pasted lines| R
  D --> R[Regular expression rules]
  A -->|draft a reply| G[Reply writer and checks]
  G -->|optional HTTP call| M[Model endpoint]
  G --> T[Standard template]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One HTML page with its script inside |
| Storage | Python objects in memory, no database |
| AI | An optional model endpoint at `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-agent-case-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn casedesk.api:app --port 8080
```

Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** state is held in memory and shared by visitors. **Reset sample data** resets it for everyone. A model call sends the case number, device, subject, finding and fix steps, not the log lines. It also sends the caller's address, as the server sees it, in a request header.
- **Escalation:** both kinds need a diagnosis first. Development also needs a fault the rules mark as a product defect, which is only the upgrade rollback.
- **Trend:** a fault is flagged when it appears at 3 or more different partners.
- **Commands:** the app lists commands for a technician and has no code that runs them.
- **Limits on pasted logs:** the rules read the first 400 lines, and the first 400 characters of each. A paste over 20,000 characters is refused.
- **Data:** nine invented cases in `src/casedesk/data.py`, written in a simplified log format.
- **Tests:** they cover the sample diagnoses, the trend and defect report, some escalation and closing rules, some rejected drafts and some API routes.
- **Not included:** sign-in, a connection to a real monitoring or security console, and sending email.
