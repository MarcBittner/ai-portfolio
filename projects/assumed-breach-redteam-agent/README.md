# Practice attack on a made-up payments company

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://assumed-breach-redteam-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A security lead wants to know how far an intruder could get from read access to build logs, and
whether anyone would notice. This app plays that intruder against a simulated payments
company, within fixed rules, and shows what to fix first. No real system is touched.

**Live demo: [assumed-breach-redteam-agent.demo.tanglement.ai](https://assumed-breach-redteam-agent.demo.tanglement.ai)**

The company, its systems and every response are invented.

![Outcome of a run and the steps of the attack path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assumed-breach-redteam-agent/docs/main.webp)

## Try it

1. Press **1. Run the operation**. The run holds back two steps for approval: a second admin key and a payout account change. It shows 4 confirmed findings, and the alarms saw 1 of 5 successful steps.
2. Press **2. Approve persistence and money-movement steps**. The payout account is changed in a dry run, where no money moves.
3. Press **3. Add the proposed detections**. The alarms now see 6 of 7 successful steps.
4. Press **4. Apply one fix that breaks the chain**. The same attack stops early and the goal is not reached.
5. Press **5. Ask: is this alert ours?**. One sample alert belongs to the test. The other should be treated as a real incident.

## What it does

| Part | What it does |
|---|---|
| Outcome | The result of the run, and counts of findings, refusals and alarms |
| Attack path | Each step reached, with its request and verdict, and the response and checks where there are any |
| Findings and systemic fixes | A fix per finding, marked when it stops the attack alone |
| Detection gaps (purple team) | Proposed alarm rules for some of the steps that nobody saw |
| Incident response deconfliction | Compares a sample alert with the log of a full approved run |
| Summary for leadership | A short text a model may reword |
| Rules of engagement | What is in scope, excluded, gated and forbidden |
| Eval | Fixed scenarios with the expected result and the result now |

## How the AI is kept honest

- **The attack is planned by code, not a model.** It works from a list of 12 known techniques. The limit: it finds nothing that is not on that list.
- **The rules are checked before each step.** The card data system, the partner bank and deleting the audit trail are refused. The limit: approval is a yes or no sent with the request, so anyone calling the service can send yes.
- **Two planted look-alikes are thrown out.** Each is marked as a false alarm in the simulation and never becomes a finding. The limit: the second check you see is written text that the code does not evaluate.
- **The digits in the summary are checked.** A run of the digits 0 to 9 that is not one of the four computed numbers brings back the plain text. The limit: words and superscript digits pass, and so do 6.7 or a minus sign when the digits are known.

![Attack path with one step opened to show its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assumed-breach-redteam-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> P[Planner] --> R[Rules of engagement] --> E[Simulated company]
  E --> D[Alarm rules] --> V[Look-alike filter]
  A -->|summary only| G[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Synthetic, written in the source |
| AI | An optional chat completions gateway, for the summary |
| Tests | pytest, ruff and a scenario check |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/assumed-breach-redteam-agent
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m ruff check src tests
python -m redteam.evaluate
uvicorn redteam.api:app --port 8031
```

Then open http://localhost:8031. For model wording, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before starting. The app sends it no key and no model name.

## Technical details

- **Privacy:** there is no sign-in and no database. The summary request carries the computed text to the gateway, plus the address in the `x-forwarded-for` header if there is one.
- **Data:** each technique in the source carries a MITRE ATT&CK id, a target system, a risk class, an alarm event and, where it applies, a fix.
- **Kill switch:** the button **Kill switch after 3 steps** starts a fresh approved run that stops after three executed steps.
- **Alert check:** it matches only the source address and event type against a full approved run. Time is not compared.
- **Scenarios:** `python -m redteam.evaluate` exits with 1 if one fails. They guard the simulation and do not measure finding unknown flaws.
- **Not included:** no real network, cloud or command-and-control connectors.
