# Royalty Answer Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://royalty-answer-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A music label's operations team is asked what an artist is owed and why. The answer sits in
two places, streaming statements and contract terms. This desk works out the figure, shows
the clauses behind it and lets a person approve the payment.

**Live demo: [royalty-answer-desk.demo.tanglement.ai](https://royalty-answer-desk.demo.tanglement.ai)**

The artists, contracts and figures are invented.

![The question box, the sample questions and the roster of artists](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/royalty-answer-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then the question **How much do we owe The Paper Harbors for Q3?** You see USD 5,919.03, the **Figures** behind it and the **Contract clauses used**.
2. Press **And for Q2?** The desk remembers the artist and answers for the earlier quarter.
3. Press the button that offers to send the 2026-Q2 payment for approval. Open the **Approvals** tab, type a name in **Your name** and press **Approve**. The **Audit trail** shows who proposed it and who approved it.
4. Go back to **Ask** and press **What does the scanned side letter for Dusty Okafor say?** The letter contains an order aimed at software. It is shown as a flagged quote and is not obeyed.
5. Open **Release check**, set **Change to test** to **Proposed: skip the reserve holdback in payouts** and press **Run check**. It reads "Release blocked" and shows the wrong figures.

## What it does

One page with three tabs.

| Tab | What it does |
|---|---|
| Ask | Answers a question with figures, clauses and the steps taken |
| Approvals | Payments waiting for a person, and the audit trail |
| Release check | Tests a proposed change against twelve questions with known answers |

## How the AI is kept honest

- **Money is worked out in SQL and code.** A language model words the answer, and sorts the question when the rules find nothing. If it is missing or its draft fails the check, you get the sentence written by code.
- **A draft is checked before it is shown.** It must name the artist, include the figure asked for and use no number that was not in the facts. The check compares numbers, not meaning. A draft that swaps two real figures passes, so the figures stay on screen beside it.
- **Text in a contract is treated as data.** A clause that looks like an order to software is flagged, and its text is not sent to the model. This is a pattern match. An order in other words is not caught.
- **A person approves each payment.** The server refuses to propose one for an artist on hold, or the same one twice. The approver is a typed name, not a signed-in user.
- **A proposed change is tested against known answers.** The payouts are worked out a second time in separate code. The check runs without the model, so it says nothing about the model's wording.

![The release check with its twelve known questions, all passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/royalty-answer-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] --> A[FastAPI app]
  A --> P[Plan: rules first, then the model]
  P --> T[Tools: ledger and clause search]
  T --> D[(PostgreSQL)]
  T --> W[Answer written by code]
  W --> M[Model rewords] --> K[Number check]
  K -->|pass| O[Answer]
  K -->|fail or no model| W2[Code answer kept] --> O
  O --> H[Person approves payment] --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Screen | TypeScript, React 18, Vite 6 |
| Data | PostgreSQL through psycopg, with full-text search over the clauses |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL`, with code-written answers when there is none |
| Tests | pytest against a real PostgreSQL, and Vitest |

## Run it

Needs Python 3.11 or later, Node 22 and Docker for the database. Starting the app replaces the desk's tables, so point it at an empty database.

```bash
cd projects/royalty-answer-desk
docker run -d --name royalty-db -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:15
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres
cd web && npm ci && npm test && npm run build && cd ..
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m royaltydesk   # http://localhost:8080
```

## Technical details

- **Data:** five artists and three quarters of statements, loaded at start. Visitors share it, and anyone can press **Reset sample data**.
- **Privacy:** a question goes to the gateway with the figures and clauses found for it, and the visitor's network address as an id. The database keeps each question's outcome and time taken, not its text.
- **Planning:** rules sort the question first. The model is asked only when they find nothing. Clause search adds a short list of synonyms.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. The request sends no API key and no model name.
- **Tests:** they cover the release check, advances carried across quarters, follow-up questions, the draft check and approvals.
- **Limits:** "Release blocked" is a message on a screen. It is not wired to a deployment.
- **Not included:** sign-in, document scanning, vector search and actual payments.
