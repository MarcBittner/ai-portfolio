# Client brief to project plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://app-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The first week of a software project goes on turning a short client brief into decisions, risks and
a plan. This app drafts them, checks the plan against the size of the team and keeps the brief
sentence behind each fact, so a person can accept or reject each decision.

**Live demo: [app-kit.demo.tanglement.ai](https://app-kit.demo.tanglement.ai)**

The clients and briefs are invented.

![A tight plan with its risks and the sentence behind each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rapid-prototype-ai-app-kit/docs/main.webp)

## Try it

1. Press **1. Show the tight plan (client 1)**. With the sample brief, the plan has 10 engineer-weeks of work against 11.2 available, after SOC 2 evidence collection moved past launch.
2. Press **2. Ask the model**. A model risk is offered with **Add to risks** only if its quote is in the brief it was asked about.
3. Press **3. Reject a decision, then undo**. A decision is rejected, then restored. The **Audit** tab lists both steps.
4. Press **4. Try as a client viewer**. A write is refused with 403, and another client's workspace answers 404.
5. Press **5. Show the eval** for the scores, including a paraphrase the reader of the brief misses.

## What it does

| Tab | What it does |
|---|---|
| Decisions | Proposed architecture choices with reasons; accept, reject or edit |
| Plan and risks | Phases, capacity, what moves after launch and the risk list |
| Checklist | Deployment items that can be ticked |
| Starter files | A database schema and a package file for the client project |
| Brief | Edit the client text and rebuild the analysis |
| Audit | Who changed what, and undo from the top bar |
| Eval | Fixed and generated briefs used to score the rules |

## How the AI is kept honest

- **Rules make the plan.** Facts, stack, risks, capacity and checklist come from code that reads the brief. The model adds a summary and suggests a risk. Limit: the reading is keyword based and misses paraphrases.
- **The summary is checked for numbers.** A model summary without the digits of the risk count and both effort figures is not shown. Limit: the check looks for digits only, so wrong wording or larger numbers around them can pass.
- **A model risk must quote the brief.** The quote has to appear in the brief that was asked about, and a person adds it. Limit: the check does not judge whether the title follows from the quote.
- **A short plan says so.** When the work does not fit after the allowed cuts, the risk list states how many engineer-weeks are missing. Limit: work items have fixed, invented effort costs.

![A model risk suggestion with its quote from the brief](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rapid-prototype-ai-app-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Client brief] --> X[Fact extraction]
  X --> R[Decision, plan and risk rules]
  R --> S[Session workspace and audit]
  P[Web page] --> A[FastAPI]
  A --> S
  A -->|on request| M[Model gateway]
  M --> G[Checks]
  G --> S
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn, with Pydantic request bodies |
| Page | One HTML file with a script |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL` |
| Storage | In memory, one workspace set per session id that the browser keeps |
| Tests | pytest and an offline evaluation |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8041.

## Technical details

**Capacity.** Team size times weeks times 0.7. Mobile, GDPR, SOC 2 and AI work can be cut, in that order, until the plan fits.

**Access.** The demo has a consultant and two read-only client viewers. You pick the user on the page, and there is no sign-in, so this shows the rules and is not real protection.

**Privacy.** With a gateway set, asking the model can send the brief, a summary line and your network address to it. The server keeps 200 sessions in memory, and undo goes back 20 changes.

**Evaluation.** 3 hand-labelled briefs and 30 generated ones. The generated briefs use the reader's own vocabulary, so their scores catch breakage, not real accuracy.

**Not included.** A database, sign-in, file upload and export to a tracker.
