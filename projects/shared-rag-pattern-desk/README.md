# Shared RAG Pattern Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-rag-pattern-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A manager's AI engineers sit in different product teams, and each built its own way to look up
documents before the assistant answers. One shared version sounds better, but it can break a team
and turn its owner into a queue. This app tests both before anyone moves.

**Live demo: [shared-rag-pattern-desk-demo.tanglement.dev](https://shared-rag-pattern-desk-demo.tanglement.dev)**

The teams, pages, test questions and hours are invented.

![The verdict on one lookup for five teams, and the parts that can be shared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-rag-pattern-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **Do not roll this out yet**: the total rises from 45 to 46 of 54, but the Contracts team drops from 11 to 7 of 12.
2. Next to Contracts press **Show what breaks**. Questions about the 2023 agreement lose their page. Press **Let teams keep old versions** and **Let teams keep match floor**. Contracts is back at 11, and the verdict turns to **Ready to roll out, in the order below**.
3. Under **Word list**, press **Let teams keep word list**. The owner of the shared parts now gets 2 requests a quarter instead of 14.
4. In the Support row press **Show answers**. One answer is lost, because a replaced page came back. Press **Ask the team to change it**. The total is 53 of 54.
5. In the last section press **Write the 1:1 note** for Support. It names the numbers, the hours and the work to pause.

## What it does

| Part | What it does |
|---|---|
| What is shared, and what stays with the team | Five parts of the lookup, each shared or kept, with advice and its reason |
| What it does to each team's answers | Each question side by side, with the part that caused a loss |
| The week of whoever owns the shared parts | Last quarter's fixes played again, with the wait for a fix |
| Who moves first, and what to say in the 1:1 | Order, free hours, and a note for each engineer |
| Your own teams | Six CSV tables to edit, paste or read from a file |

## How the AI is kept honest

- **The lookups really run.** `look_up` in `lookup.py` ranks passages with BM25 for each team's questions, once with today's settings and once with the plan. Limit: it matches words, not meaning, and it tests the passage found, not the text a model would write from it.
- **A better total does not excuse a must-pass failure.** `verdict` in `decide.py` blocks a team first on that, then on more losses than gains. The screen says if it fails today already. Limit: a team has to mark the right questions.
- **Small samples are called small.** Under 10 questions the app advises a trial, unless the plan repairs a must-pass question. Gains count as clear when luck alone would give them in at most 1 of 10 tries. Limit: a setting tuned on the same questions looks better than it is.
- **The queue comes from the change log.** The same fault in two teams counts as one shared fix. If the answers hold, a wait of more than a week or a backlog at the end turns the verdict into a bottleneck. Limit: it assumes the next quarter looks like the last.
- **A model may reword a note, code decides if it is shown.** A new number, a missing must-keep point or the name of another team means the fixed wording stays, and the screen says why. Limit: a wrong claim without a number can pass.

![Contracts: the 2023 question, today and under the plan, with the part that caused it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-rag-pattern-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: plan and tables] --> A[FastAPI]
  A --> T[tables.py: read and check]
  T --> D[decide.py: verdicts, advice, queue]
  D --> L[lookup.py: search per question]
  D --> N[notes.py: 1:1 note]
  N -->|optional| M[Language model] --> C[checks]
  N --> B
  C --> B
  D --> B
```

## Stack

| Layer | Choice |
|---|---|
| Lookup, rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/shared-rag-pattern-desk
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn patterndesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores no table. The browser keeps the plan and your tables and sends them with each request, so a restart loses nothing.
- **Advice:** each shared value is tried against the teams' own, with the rest of the plan in place. So the advice for one part can change when another part does.
- **Limits:** 8 teams, 120 pages, 120 questions, 400 passages, 400 KB. Two tests run at a time, for at most 6 seconds each.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format, with `LLM_API_KEY` and `LLM_MODEL` if it needs them. Without it, or when it fails, the fixed wording is used and the screen says so.
- **Tests:** match shares, luck, queue and move plan were worked out by hand.
- **Not included:** embeddings, a connection to your evaluation tool or ticket system, sign-in, and moving any code.
