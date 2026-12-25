# Answers and bookkeeping drafts for a homeowners' association

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hoa-accounting-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Whoever manages a homeowners' association answers owners' questions and then does the
bookkeeping that follows. This app answers from the account records and the association's
rules, shows which records it used, and prepares a charge or payment plan for approval.

**Live demo: [hoa-accounting-assistant.demo.tanglement.ai](https://hoa-accounting-assistant.demo.tanglement.ai)**

The association, owners, documents and money are invented.

![A drafted late fee waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hoa-accounting-assistant/docs/main.webp)

## Try it

1. To start clean, open **Approvals**, press **Reset demo**, then return to **Ask**. The data is shared by all visitors. Press **How much is the late fee?** The answer names the rule section it used.
2. Press **Draft a late fee for unit 103**. It shows the balance, a draft waiting for approval and the source rows used. If no draft appears, untick **Language model** and press it again.
3. Open **Approvals** and press **Approve**. Open **Data quality**: unit 103's balance has gone up by the $25 fee.
4. Return to **Ask** and press **Draft a late fee for unit 104**. No draft is made, because a bank deposit for that unit is not posted yet.
5. Open **Retrieval eval** to compare keyword, vector and combined search on ten questions.

## Screens

| Screen | What it does |
|---|---|
| Ask | A question or a request, with switches for the model, search and drafting |
| Approvals | Drafts to approve or reject, and the demo reset |
| Data quality | Rejected rows with reasons, unit balances, feed age and counts |
| Retrieval eval | Where the right rule section ranks for each test question |

## How the AI is kept honest

- **A draft posts nothing.** Approving a late fee adds the $25 charge, and approving the same draft again adds nothing. The limit: there is no sign-in, so any visitor can approve.
- **An unposted bank deposit stops the draft.** The unit's balance leaves the deposit out, and no charge or plan is drafted until it is posted. The limit: the demo has no button to post it.
- **The model's answer is spot checked.** Section ids and figures in it are compared with the facts, and a reply that fails is replaced by a rule-written one. The limit: it is pattern matching, so a wrong figure or id can pass.
- **A model's choice of draft must match the wording rules.** If the model's reply gives another draft's name, or another unit, as plain text, the rules decide. The limit: it can pick a lookup where you asked for a draft, and the rules read "Was a late fee charged to unit 103?" as a request.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hoa-accounting-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> G[agent.py: plan, tools, answer, draft]
  G --> S[search.py: rule sections]
  G --> D[data.py: cleaned account rows]
  G --> M[Optional language model]
  A --> P[Approval queue in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic, NumPy |
| Page | React, TypeScript, Vite |
| Model | A chat completions service at `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 or newer and Node (the image build uses 22). Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web && npm ci && npm test && npm run build && cd ..
uvicorn hoa.app:app --port 8080
```

## Technical details

- **Data:** fixed invented rows are checked and de-duplicated into one account per unit, each keeping its source row ids. Rows that fail are listed with the reason.
- **Search:** keyword (BM25), a vector made from the documents' own letter groups (not a neural model), and a fusion of the two.
- **No model:** without `LLM_GATEWAY_URL`, rules write the answers, and the page says so.
- **Payment plan:** the draft spreads the balance over 6 months. Approving it records the decision and posts no charge.
- **Privacy:** with a model service set and the switch on, a question with a unit number from 100 to 199 standing alone, or one that matches a rule section, goes to that service with the visitor's address as the app sees it. An account question can send the owner's name and balance too.
- **Tests:** they cover the data cleaning, search, drafting rules and the answer display.
- **Not included:** sign-in and saved state. There are ten rule sections and ten test questions.
