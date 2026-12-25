# Prototype to production desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prototype-to-production-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

Staff often build handy tools faster than a technology team can look after them. This app
says which tools are ready to become supported services, which datasets can be trusted, and
whether the support team has the hours to carry a chosen plan.

**Live demo: [prototype-to-production-desk.demo.tanglement.ai](https://prototype-to-production-desk.demo.tanglement.ai)**

The tools, teams, datasets and figures are invented.

![The prototype list with each tool's readiness status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-to-production-desk/docs/main.webp)

## Try it

1. On **1. Prototypes**, read the summary: 2 of 7 tools are ready. Press the row for P2 to see what is missing.
2. Press **2. Data trust**. 4 of 7 datasets are certified, and each gap is written out.
3. Press **3. Promotion plan**. The proposed pair frees 90 staff hours a week and needs 9 of 12 support hours.
4. Press **Program leads' ask**. The plan is now blocked by uncertified data, and support load reads 21 of 12 hours.
5. Press **Proposed plan**, then **Draft the note to the executive team with the model**. The page says who wrote the note.

## Screens

| Screen | What it does |
|---|---|
| Prototypes | Each tool, who built it, its hours and its status |
| Data trust | Each dataset, its source and steward, and its gaps |
| Promotion plan | A choice of tools, the hours freed, the support load and a note to leaders |

## How the AI is kept honest

A model only words the note to leaders. Code works out the plan.

- **A tool is ready only when its conditions hold.** It needs an owner, a runbook, monitoring, certified data and, for sensitive data, a security review. The limit: these are flags in the sample data, not checks of a real system.
- **Figures in digits are checked against the plan.** A note with a digit number or tool id that fails the check is not used. The limit: a right number in the wrong place passes, and numbers written as words are not checked.
- **A blocked plan has to read as blocked.** A model note about a blocked plan needs words such as blocked or cannot. The limit: this is a word match, so a sentence can pass it and still mislead.
- **The page works without a model.** With no gateway, or when the gateway reports an error, the note written by code stays. The limit: an oddly shaped reply may fail the request.

![The promotion plan blocked by data that is not certified](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-to-production-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> C[Sample tools and datasets]
  C --> P[Readiness and capacity rules]
  P --> N[Note written by code]
  A -.->|on request| M[LLM gateway]
  M --> K[Checks on numbers, ids and blocked wording]
  K --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Model | Optional, through an LLM gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/prototype-to-production-desk
pip install -e ".[dev]"
pytest
uvicorn p2p_desk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to let a model word the note.

## Technical details

- **Certified data** means a named steward, refreshed within 7 days, at least 95% complete and one agreed definition.
- **Plan:** support capacity is 12 hours a week. A tool's hours are fixed figures in the sample.
- **Privacy:** what goes to the model is the note about invented tools. No box takes free text.
- **Visitor limits:** the app sets none of its own.
- **Not included:** sign-in, a database, editing the tools or datasets, and links to real systems.
