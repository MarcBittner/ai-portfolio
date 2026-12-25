# AWS LLM Workflow Prototype Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-llm-workflow-prototype-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An analyst wants to know which of this week's 240 field reports need a person now. A quick script
proves the idea, then stops at the first bad record. This lab runs the same steps twice, once as
the quick prototype and once hardened, so you can see what the hardening buys.

**Live demo: [aws-llm-workflow-prototype-lab-demo.tanglement.dev](https://aws-llm-workflow-prototype-lab-demo.tanglement.dev)**

The reports and sites are invented. The AWS services are small stand-ins inside the app, and no cloud account is used.

![The prototype and the production version of the same run, side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-llm-workflow-prototype-lab/docs/main.webp)

## Try it

1. Read **The workflow**. It lists five stages, each with the service it stands for.
2. Press **1. Run the prototype**. It stops at report R017, and 223 reports are left unprocessed.
3. Press **2. Run the production version**. It processes 234 reports, retries 3 after a throttle, and sets 6 bad ones aside by id. It finds 86 that need action now.
4. Tick **let a model word the briefing** and press **2. Run the production version** again. The line under **Shift briefing** says who wrote the text. If no model address is set, it says so and keeps the text written by code. A model can be slow.

## What it does

- **The workflow** shows the stages: raw file, parsing and scoring, storage, a SQL query and the briefing.
- **Prototype** is one loop with no guards. It gives up on the first empty or throttled report.
- **Production version** adds up to three attempts for each report and a dead-letter queue for bad records.
- **Shift briefing** states the counts by site. A model is asked to reword it in three sentences.
- **The cost and time rows** estimate cloud cost per run and the hand tagging replaced.

## How the AI is kept honest

- **Code does the counting.** Written rules score the reports that reach scoring, and a SQL query counts the urgent ones. The model gets the finished sentences to reword. It does not see the reports, so it cannot spot an urgent one that the rules missed.
- **Numbers in a model briefing are checked.** The check compares digit groups in the model text with the counts from the run. It does not check units or placement. In a trial, two swapped counts passed, and so did a number written as a word.
- **Site names are checked too.** A known site with no urgent report, spelled exactly, causes rejection. With the sample data, each of the five sites has urgent reports, so this check does not fire.
- **The briefing has a fallback.** With no model address, a refused HTTP status or a rejected text, the page shows a briefing written by code and labels it. A broken or oddly shaped reply can instead give an error or a blank text.

![The shift briefing, with the line that says who wrote it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-llm-workflow-prototype-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Workflow, prototype or production]
  D[240 generated reports] --> W
  W -->|good| T[Table and SQLite]
  W -->|bad, in production| Q[Dead-letter queue]
  T --> C[Counts by site]
  C --> R[Briefing written by code]
  R -->|if ticked| M[Language model] --> K[Number and site check]
  K --> A
  R --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inside and no build step |
| Cloud stand-ins | Python classes in memory, with SQLite for the query |
| AI | Optional chat endpoint, set by address |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn awslab.api:app --port 8080
```

Then open http://localhost:8080. To try a model, set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions` without a key, and `LLM_MODEL` if it needs a model name.

## Technical details

- **Stand-ins:** `cloud.py` borrows method names such as `put_object`, `put_item` and `send_message`, but takes simpler arguments. Real services would need other calls. The briefing goes to a chat endpoint, not to Bedrock.
- **Repeat safety:** handling one report twice leaves one row. Each run starts with empty storage.
- **Limits of the retry:** a report throttled on each of its three attempts would be dropped without reaching the dead-letter queue. In the sample data, each throttled report succeeds on the second try.
- **Cost and time:** the cost uses assumed prices and leaves out the query and the model. The time assumes 2 minutes of hand tagging per report.
- **Data:** the reports come from a fixed seed, so each run counts the same.
- **Privacy:** there is no sign-in, and the app code stores nothing about a visit. A model gets the counts and site names, plus a visitor id if the request carries one.
- **Tests:** both runs, the scoring rules, the stored counts, and a briefing accepted, rejected or missing.
- **Not included:** real cloud accounts, access policies and deployment templates.
