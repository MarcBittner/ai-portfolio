# Which office job is worth automating

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://workflow-pilot-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A heating and cooling company has several slow office jobs and wants to know which ones
software should take over. This app tries each candidate on past work the staff already did,
says ship, rework or not worth it, and then shows whether people use it.

**Live demo: [workflow-pilot-desk.demo.tanglement.ai](https://workflow-pilot-desk.demo.tanglement.ai)**

All data is invented.

![Three workflows with their test results and the call on each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-pilot-desk/docs/main.webp)

## Try it

1. Read the three cards. Enquiry routing and invoice lines say Rework because of harmful cases. Supplier credit memos say Not worth automating.
2. On the invoice card press **Test against past work**. The harmful rows include parts billed that the technician did not replace.
3. In **Prototype**, choose **Rebuilt around how the team works**. Both Rework cards change to Ship.
4. With the invoice card open, press **See six weeks of rollout**. The board line shows that week 6 supports less than the plan.
5. Press **Test against past work** on the enquiry card, then **See six weeks of rollout**. The after-hours team is throwing drafts away.

## What it does

| Part | What it does |
|---|---|
| Workflow cards | Call, agreement with staff, share handled, harmful cases and yearly net |
| Test against past work | Each past case with the staff answer, the prototype answer and the result |
| Send to a person below confidence | A slider that hands less certain answers back |
| Rollout | Weekly use by team, a next step and a line for the board |

## Why it is built this way

- **A prototype is judged on past work.** Each case has a known answer. The limit: the second prototype was written with these cases in view, so its score does not predict new work.
- **A harmful answer blocks the Ship call.** The limit: it counts among answers the prototype handled, not ones sent to a person, and each job has its own definition of harm.
- **Rollout opens after a passing test.** Other calls get a refusal from the server.
- **The board figure uses week 6.** It is recalculated from drafts people used. The rollout numbers themselves are invented.

![The rollout table with a team that stopped using drafts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-pilot-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Past cases] --> P[Prototype rules]
  C -.optional.-> M[Model]
  P --> S[Score and call]
  M --> S
  S --> R[Rollout figures]
  S --> U[One web page]
  R --> U
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI |
| Prototypes | Keyword rules, with an optional model through `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/workflow-pilot-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pilotdesk.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Yearly net:** minutes saved at $38 an hour, less $150 a month of upkeep. Ship needs no harmful case, 90% agreement and $5,000 a year.
- **Model:** when an endpoint is configured, a Language model choice appears. With the slider on the page, a reply outside the allowed answers is not counted as handled.
- **Data:** the cases and rollout counts are in `src/pilotdesk/cases.py`. There is no database.
- **Not included:** sign-in, saved edits or a link to a job or billing system.
