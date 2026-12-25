# Incident Command Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-command-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Whoever leads a security incident has to find out what happened, decide what to shut off and
explain it afterwards. This app lets an AI model help choose logs and write the summary, while
a person approves each containment step.

**Live demo: [incident-command-desk.demo.tanglement.ai](https://incident-command-desk.demo.tanglement.ai)**

Run it on your own machine.

The company, its logs and its incidents are invented. No action touches a real system.

![An open incident with its timeline and containment proposals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-command-desk/docs/main.webp)

## Try it

1. The first incident is already open. Press **Agent: next step** a few times, then **Run the rest**. The severity reaches SEV1 once the evidence shows customer data was read.
2. Read **Timeline (UTC)**. One log line that tries to give the assistant orders is marked "instruction in a log: not obeyed".
3. In the containment panel, pick **AI agent** under **Act as** and press **Approve** for disabling the access key: it is refused. Pick **Incident commander** and approve it.
4. Press **Try to alter the evidence**, then **Write postmortem**. You get a timeline, a cause, what was not checked and corrective actions.
5. Open **Board report** for response times by region, then **Check the checks**.

## Screens

| Screen | What it does |
|---|---|
| Incident | Three invented incidents: collect evidence, approve any containment, write the postmortem |
| Board report | Past closed incidents by region and cause, with a short note |
| Check the checks | Runs labelled incidents and scripted bad model drafts against the code, with no model |

## How the AI is kept honest

- **The model chooses and words; code decides.** Severity, cause, approvals and the board figures are computed in Python. Limit: nothing judges which log source the model chooses.
- **A log line that matches a list of attack phrases is kept from the model.** The summary prompt leaves it out, and the postmortem replaces its text with a placeholder. The list is short: the same order in other words gets through.
- **A model summary is checked before it replaces the code summary.** It must cite usable evidence, and code screens its wording. Limit: these are text matches. A wrong severity level, a figure that is part of a longer one, numbers written as words and a person's name can pass, so someone still has to read it.
- **Containment needs a permitted role.** The AI agent role is refused, and an approval changes the case record, not a system. The role is picked on the page and not authenticated.
- **Editing an item's text alone breaks a hash chain.** Each item's hash covers its id, time, source, text and collector, plus the hash before it. Limit: it does not cover the signal or the record count, and someone who also rewrites the hashes goes unnoticed.

![A postmortem draft built from the collected evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-command-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Engine: evidence chain, severity, approvals, board]
  D[Invented incidents in code] --> E
  A --> C[Model prompts and draft checks]
  C -->|chat completions request| G[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with inline script |
| Data | Python constants; open cases held in memory |
| AI | Optional gateway named in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m ircmd.evaluate
uvicorn ircmd.api:app --port 8080
```

Then open port 8080 on your machine in a browser. To use a model, set `LLM_GATEWAY_URL` first. The app sends it no API key and no model name, so it has to be a gateway that needs neither.

## Technical details

- **Without a model:** the playbook picks the next source and code writes the summaries, and the page says so. A gateway reply in an unexpected shape is not fully handled, and some requests fail.
- **Privacy:** the gateway receives facts about the invented incident or figures from the board report, with an `x-visitor-id` header taken from the forwarding header or the client address.
- **Severity:** unless an approved change explains the activity, customer data read gives SEV1 and starts a 72 hour notification clock. The notification periods are illustrative; lawyers decide the real ones.
- **Limits:** the log collectors return fixed data. Cases live in memory, the newest 500, and are lost on restart.
- **Tests:** severity, the model's source choice, approval roles, the excluded log line, draft checks, the board note, unknown ids and the guided path.
- **Not included:** real log sources, a login, a database or any action on a system.
