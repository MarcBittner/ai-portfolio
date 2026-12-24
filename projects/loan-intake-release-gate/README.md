# Release gate for AI that reads loan documents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-intake-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team that reads mortgage documents with software needs to know whether a change to that step is safe to ship. This app scores each proposed change on a labelled set and compares it with what runs today. It also asks whether the team's AI tools speed delivery without more incidents.

**Live demo: [loan-intake-release-gate.demo.tanglement.ai](https://loan-intake-release-gate.demo.tanglement.ai)**

All documents, names and team figures are invented.

![A blocked change and the values it would have recorded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-intake-release-gate/docs/main.webp)

## Try it

1. Choose **Appraisal draft, value not yet set** and press **Read it**. The appraised value stays blank and goes to a person, although a contract price is one line above.
2. Press **Ask the model**. A proposed value is checked against the page. With no model connected, the rules answer and say so.
3. Press **Prompt change: never leave a field blank**. It is BLOCKED, with five wrong values listed.
4. Press **Cost change: send only the top of each page**. It is BLOCKED for five missed fields.
5. Press **Refactor: read the labelled line, else abstain**, which SHIPS. Then press **Show the scorecard**.

## What it does

| Part | What it does |
|---|---|
| Read a loan document | Eight sample documents, read by rules or by a model |
| Someone proposes a change to the intake workflow | Three proposed changes, each scored against today's reader |
| Is the team's AI workflow worth it? | Four workflow steps, with and without AI, and a call for each |

## Why it is built this way

- **A wrong value counts apart from a blank.** A change is blocked if it records more wrong values than today, or its accuracy is lower. A change that fixes one field and breaks another the same way ships.
- **A model value needs the labelled line.** Code accepts it when it equals the text after that field's label and has the expected shape. If the page itself prints a wrong figure, it is accepted.
- **The changes are fixed code.** They stand in for a prompt change, a context cut and a refactor, so the gate result repeats. The refactor runs the same function as today, so it ships.
- **Speed alone does not earn a rollout.** A step is rolled out when median cycle time falls and the incident rate, rounded to one decimal, does not rise. Rework is shown but does not decide.
- **A small sample gets no call.** Under 10 changes on either side, the answer is keep measuring. It does not test whether a difference is chance.

![A field blocked because the page does not say the value](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-intake-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[gate.py: score and compare]
  G --> E[extract.py: readers and check]
  G --> D[documents.py: labelled set]
  A --> D
  E --> D
  A --> S[delivery.py: scorecard]
  A --> E
  A -->|Ask the model| L[llm.py]
  L -->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with inline script |
| Reader | regular expressions on labelled lines |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Data | Python lists, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/loan-intake-release-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn intake.api:app --port 8080
```

## Technical details

- **Data:** eight documents and 18 labelled fields: pay stubs, W-2s, bank statements, an appraisal and a draft.
- **Model call:** up to 120 output tokens. A gateway answering HTTP 429 is tried up to four times, 8 seconds apart.
- **Model failures:** a refused connection, an offline tier, or reply text with no JSON object or none of the expected keys falls back to the rules. Outside the offline tier, a reply with null content makes the request fail.
- **Privacy:** with a gateway set, **Ask the model** sends it the sample document and an address from the request.
- **Tests:** pytest covers the gate, the check on model values, the scorecard calls and some routes.
- **Not included:** file upload, scanned images, sign-in, a database, real change records.
