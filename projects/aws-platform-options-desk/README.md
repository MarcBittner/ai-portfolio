# Platform options desk: compare choices and see if the answer holds

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-platform-options-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A lead cloud architect has to defend choices: where a new service runs, how teams get
generative AI, how accounts are governed. This desk scores the options, tests how weight changes
move the result, and writes a short record.

**Live demo: [aws-platform-options-desk.demo.tanglement.ai](https://aws-platform-options-desk.demo.tanglement.ai)**

The decisions, scores and radar items are invented.

![Scored options for where a new API should run, with a sensitivity note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-platform-options-desk/docs/main.webp)

## Try it

1. Open the page on **Options analysis**. The first decision is about a claims API. "Lambda behind API Gateway" is recommended, "Self-managed instances" is excluded, and the answer is marked **Sensitive**.
2. Drag the slider "Reuse across the three teams" to 40. The recommendation moves to "EKS with shared platform add-ons". Press **Reset weights**.
3. Press **Explain in plain words**. A short text appears with a "Written by" line.
4. Choose "How should teams get generative AI on AWS?" in the list. The public model API option is excluded.
5. Open **Technology radar** and press **Try to advance** on "Managed runtime for AI agents". It is blocked for three reasons. Fill the three boxes and press again: it is cleared to move to trial.

## What it does

| Part | What it does |
|---|---|
| Options analysis | Ranks options by weighted score and marks the excluded ones |
| Weights | One slider per criterion, with a reset |
| Sensitivity | Moves one weight's share at a time and reports a shift found by that test |
| Explain in plain words | Asks a model, or a template, to state the result |
| Decision record | Writes context, constraints, weights, options, recommendation and status |
| Technology radar | Says whether an item may go from assess to trial to adopt |

## How the AI is kept honest

- **A failed constraint removes an option.** It cannot be recommended, whatever its score, and is listed last. Limit: who fails what is written by hand in the data, not worked out from the constraint text.
- **The summary's digit groups are checked.** A reply with a group of digits that the template sentence lacks is replaced. Limit: words are not checked, and "8.100" passes if 8 and 100 are there. A reply saying "Pick the self-managed one" passes.
- **The radar gates list what is missing.** Limit: the text is not judged, an empty list sent to the API counts as filled, and nothing is saved.

![The technology radar showing why an item is blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-platform-options-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented decisions and radar] --> A
  A --> S[Scoring, sensitivity, gates]
  A --> M[Model gateway over HTTP]
  M --> N[Number check]
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, one static page |
| Data | Python lists in `data.py`, no database |
| AI | A chat completions endpoint set by `LLM_GATEWAY_URL`, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/aws-platform-options-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn optdesk.api:app --port 8040
```

Then open http://localhost:8040.

## Technical details

- **Score:** each option is scored 1 to 5 on each criterion. Weights are normalised and the total is scaled to 100.
- **Own decision:** `POST /api/analyze` takes a built-in `decision_id` or a `decision` object of your own, with optional `weights`.
- **Radar:** `POST /api/radar/advance` applies the gate to a copy of an item. The page has no box for adding evidence.
- **Model failures:** with no gateway, or one that refuses the connection, the template is shown. Some bad replies, such as null text, make the request fail.
- **Model request:** no key and no model name are sent.
- **Privacy:** no database and no accounts. A gateway is sent a fixed instruction, the template text and a visitor value.
- **Tests:** they cover scoring, constraints, sensitivity, input checks, the radar gates, the record and the number check.
- **Not included:** no cloud account is read or changed.
