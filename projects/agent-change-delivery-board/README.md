# Delivery board for agent-written changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-delivery-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When agents write much of the code, review can become the queue that moves a promised date.
This page shows each open change, the review it needs, whether the promised dates will hold,
and a note for the product and sales teams.

**Live demo: [agent-change-delivery-board.demo.tanglement.ai](https://agent-change-delivery-board.demo.tanglement.ai)**

The company, the changes and the past quarter are invented.

![Promised dates with their forecasts and the changes behind one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-delivery-board/docs/main.webp)

## Try it

1. The page opens with one sign-off reviewer: "3 of 4 dates will be missed". Press "2" and no date is missed.
2. Press "1", select **Second custodian sync**, then **Cut from scope** next to CH-403. That date moves from missed to at risk.
3. Select **SOC 2 audit trail export**. CH-408 got a lighter review than it needs and is marked as held.
4. Press **Try to break the checks**. One faithful reply is accepted and four bad ones are rejected.
5. Press **Hostile spec**: the spec asks for the lowest tier and gets the highest. Then press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Promised dates | A forecast for four commitments, with buttons for one, two or three reviewers |
| Changes | Author, stage, review tier with its reasons, and days left |
| Note | A short status report on the dates and held changes |
| New spec | The review tier for a change you describe |
| Last quarter | Time to production and defects that escaped, agent against engineer |
| Eval | Labelled specs scored by tier |

## How the AI is kept honest

- **Dates and holds come from code.** The model can reword the note, and code writes it first. The limit: the forecast uses fixed days per stage and tier, and one shared queue for the top-tier sign-offs.
- **A model cannot lower the review tier.** Code finds the lowest tier from words in the spec. The word list is short, so a risky change can be rated too low unless a model raises it.
- **A reworded note is checked against the original.** One that drops a late forecast date or a held change is rejected. Numbers are only partly checked, and softer wording can pass.
- **The model's reason is not checked.** It appears, cut to 200 characters, when the model raises the tier.

![The note to the product and sales teams and the rejected replies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-delivery-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[board.py: forecast and quality]
  A --> I[intake.py: tier of a new spec]
  A --> N[note.py: note and checks]
  I --> T[tiers.py: rules]
  A -->|optional| L[llm.py]
  L --> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own browser script |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Written and generated in code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/agent-change-delivery-board
pip install -e ".[dev]"
pytest -q
python -m delivery_board.evalrun
uvicorn delivery_board.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser. Set `LLM_GATEWAY_URL` before starting to use the model buttons.

## Technical details

- **Tiers:** T1 needs passing checks, T2 one engineer, T3 the code owner and a security reviewer. A new spec is matched against a fixed word list. The changes on the board carry labels written in code.
- **Forecast:** each reviewer clears half a sign-off per working day. Zero or one spare working day reads as at risk, and less reads as missed.
- **Past quarter:** 240 generated changes, in which skipped review is planted as the main cause of escaped defects. It is not evidence about real teams.
- **Eval:** 17 labelled specs. It passes with at most one set too low, and the rules miss one.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. Some odd reply shapes fail the request.
- **Privacy:** with a gateway set, the model buttons send it the spec or the note.
- **Limits:** nothing connects to a real repository or tracker, and there is no login. The app saves nothing.
