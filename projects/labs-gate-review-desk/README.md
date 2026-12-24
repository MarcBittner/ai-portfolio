# Labs Gate Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://labs-gate-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A drug maker runs small AI squads that each want more time or a move to product. Weak bets that go on hold the few
specialists that proven ones need. This desk reads what people did with each tool, says stop, continue, transfer or
scale, and checks that two engineering hubs can staff the answer.

**Live demo: [labs-gate-review-desk-demo.tanglement.dev](https://labs-gate-review-desk-demo.tanglement.dev)**

The drug maker, its squads, people and figures are invented.

![The gate review: each bet's slide, its log, the bar and the decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/labs-gate-review-desk/docs/screenshot.png)

## Try it

1. Press **Open** Batch deviation drafts, the dark button. The squad asks for more time. The page shows why that time cannot settle the question.
2. Press **Give it more time anyway**. The squad keeps its validation specialist. **What your call does to the rest** shows that Submission document check no longer fits.
3. Press **Undo the last change**, then **Back to the gate review**. Under **People on the bench**, set Validation specialists in West to 2. Protocol amendment drafts moves from waiting to going.
4. Open **Medical question answers**. The slide says 91%. Without the cases the squad ran itself, the log says 66%. Press **Write the message** for a text to the squad.
5. Open **Minutes** for the full record. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Gate review | The decision on each bet, the people in both hubs, and the gate rules you can change |
| Minutes | The decisions, reasons and next steps as text to copy |
| Your own data | Takes your log and your list of bets, by paste or file |

Press a bet's name for its six checks, your own call on it, the message to the squad and the values behind it.

## How the AI is kept honest

- **Code decides, the model only writes the message.** The decision is fixed before the model is asked. If its text does not open with that decision, or holds a number that is not in the facts, fixed wording takes its place. The check does not judge tone or shades of meaning.
- **The squad's own cases are left out.** This works for the logins you list. A colleague's login that is not listed still counts.
- **More time is given only when it can change the answer.** The desk works out how many cases the extension brings and how many people must keep. If the log makes that too unlikely, the bet stops. It assumes that use goes on at the pace of the last four weeks.
- **Proven work gets people first.** The desk picks the set of passed bets with the most value that both hubs can staff. Then it gives time to the others. It plans by person-weeks, not by name or date.
- **The screen says who wrote the message.** It names the model or the fixed rules, and why a model text was refused.

![A weak bet gets four more weeks, and a proven one loses its place](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/labs-gate-review-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, review kept in the browser] -->|log, bets, people, rules, calls| A[FastAPI]
  A --> G[Six checks per bet] --> P[Best set two hubs can staff] --> W[Reasons and minutes]
  W --> B
  B -->|one bet| M[Message]
  P --> M
  M --> L[Language model, if set] --> C[Check of decision and numbers] --> B
  M --> R[Fixed wording] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python, FastAPI, Pydantic |
| Page | TypeScript, React, built with Vite |
| Model | An OpenAI-compatible endpoint, called with httpx |
| Tests | pytest for the rules and the API, Vitest for the page logic |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/labs-gate-review-desk
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn labsgate.main:app --port 8080
```

Or build the container: `docker build -t labs-gate-review-desk .`

## Technical details

- **Range:** a 90% Wilson interval of the share of answers people kept. It treats cases as independent, although several come from the same person. The check on active people limits that, it does not remove it.
- **Money:** the value counts the low end of the range and the full model invoice. The value of a kept answer is what the process owner signs. The desk does not test it.
- **Hubs:** each hub does its own work first. Help from the other hub costs 25% more effort by default. Work whose data may not leave its region gets no such help.
- **Privacy:** the review lives in the browser's local storage. The server gets it with each request and stores nothing. With a model connected, the message facts go to that model. The log lines do not.
- **Model:** `LLM_GATEWAY_URL` sets the address, `LLM_MODEL` the name and `LLM_GATEWAY_KEY` the key. Without an address, or when the model fails, fixed wording is used.
- **Limits:** up to 14 bets and 20,000 log lines. The plan covers one quarter of 12 weeks and four skills.
- **Not included:** sign-in, a live link to a gateway, sending messages, and planning by person.
