# Security and privacy program cockpit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-privacy-program-cockpit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security and privacy leader has to know which controls work, which risks need a decision
and which privacy requests are about to miss a legal deadline. This app puts those on one
screen set, works them out from its records and keeps a log of the decisions.

**Live demo: [security-privacy-program-cockpit.demo.tanglement.ai](https://security-privacy-program-cockpit.demo.tanglement.ai)**

The brokerage, its vendors and its records are invented. The legal deadlines are short paraphrases, not legal advice.

![The board with posture, red counts and top risks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-privacy-program-cockpit/docs/main.webp)

## Try it

1. On **Risk register**, open K5. Choose "Accept", type a name, set 200 days and press **Record decision**. It is refused because the limit is 180 days.
2. Choose "Accept" and type the name again, keep 90 days and record it. The row now shows the acceptance and its end date.
3. On **Privacy requests**, two requests are overdue. Press **Extend** on DS-1046 and give a reason. The due date moves.
4. On **Vendors and AI tools**, press **Approve** for the AI call notetaker. It is refused: its findings are critical.
5. Back on **Board**, press **Draft summary with model**, then **Open memo**. **Audit** lists the decisions you made.

## Screens

| Screen | What it does |
|---|---|
| Board | Posture score, posture by framework function, top risks and key counts |
| Risk register | Inherent and remaining risk, linked controls, treat, accept or transfer |
| Privacy requests | Due dates by law, stages and one extension |
| Data map | Processing activities with assessment, retention and transfer findings |
| Vendors and AI tools | Findings by severity, then approve, approve with conditions or reject |
| Controls | Each control with its framework references and age of evidence |
| Breach clock | Notification targets for three sample incidents |
| Audit | Hash-chained list of decisions |

## How the AI is kept honest

- **The rules are code.** Scores, due dates, findings and refusals do not come from the model. The limit: the control states and evidence dates behind them are sample values.
- **The model only phrases the summary.** It is given five computed figures. The limit: the text it writes still needs a reader.
- **The draft is screened.** It is rejected for a new run of digits other than the five figures or 100, for a figure it never shows, or for length. The limit: this is a plain text match, so decimals, the letters two inside a longer word, numbers in words and figures on the wrong subject can pass.
- **A rejected draft stays out of the memo.** The memo includes model text only after it passes. The limit: an accepted summary is kept as written, even if later decisions change the figures.

![A vendor approval refused because of critical findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-privacy-program-cockpit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  S[Sample records] --> W[Workspace and rules]
  A --> W
  A -->|optional| G[Model gateway]
  G --> C[Summary check]
  C --> M[Board memo]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| State | In memory, one workspace per page load, 60 kept |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-privacy-program-cockpit
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn spp.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the memo has no model summary.

## Technical details

- **Control value:** operating with evidence up to 180 days old counts in full, older evidence half, designed but not proven 0.4, a gap nothing.
- **Remaining risk:** likelihood times impact, reduced according to the strength of the linked controls, then rounded up. Above 8 needs a decision.
- **Request deadlines:** CCPA/CPRA 45 days, GDPR and PIPEDA 30, other US states 45, each with its own extension. An extension needs a reason and is allowed once, up to the due date.
- **Vendor rule:** critical or high findings block an outright approval.
- **Log:** each entry holds the hash of the one before. It detects an edit that does not recompute the chain.
- **Not included:** sign-in, a database, connectors, or sending anything to regulators or requesters.
