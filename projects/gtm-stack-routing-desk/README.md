# Sales Tool Stack and Lead Routing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gtm-stack-routing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)

Whoever runs marketing and sales operations has two standing problems: paying for tools hardly
anyone uses, and new leads that wait too long for a first call. This desk says which tools to
keep or drop, shows what the routing rules do to waiting time and pipeline, and writes the
procedure for the rules you pick.

**Live demo: [gtm-stack-routing-desk-demo.tanglement.dev](https://gtm-stack-routing-desk-demo.tanglement.dev)**

All tools, costs, leads and response times are invented.

![Tool stack with a call, a reason, the cost and the seats used for each tool](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-stack-routing-desk/docs/main.webp)

## Try it

1. On **Tool stack**, read the savings: $106,000 a year. In the **Call** column, set Attribution dashboard to **Keep**. The savings drop to $84,000. Press **Reset calls**.
2. Open **Lead routing and SLAs**. Under today's rules 33% of qualified leads are reached within the agreed time (the SLA), 4 sit unassigned, and pipeline is $368,000.
3. Tick the four rules, from **Send partner referrals to the partner manager** to **Reassign a lead that passes its SLA**. The share rises to 62%, unassigned falls to 0, and pipeline reaches $1,002,000.
4. Under **SOP for these rules**, press **Download as a Claude skill**. You get a `SKILL.md` with your stages, routing order and SLAs.
5. Open **Ask the data**, press **Which tools have no owner?** and then **Ask**. The answer names three tools and says who wrote it.

## What it does

| Tab | What it does |
|---|---|
| Tool stack | A call for each of 14 tools: keep, cut, consolidate or fix, with the reason and the cost |
| Lead routing and SLAs | Rules to switch on and off, the effect on a sample of leads, and the written procedure |
| Ask the data | Questions answered from your current calls and rules |

## How the AI is kept honest

- **An answer with a number that is not in the data is thrown away.** Code compares each number with the facts it sent and with your question. If one is new, you get an answer written by code. Limit: a real number in the wrong place passes, and so does a number in words.
- **The model may not cut a tool you keep.** A sentence that names a kept tool next to a word like cut, drop, cancel or remove is refused. Limit: it is a word list. "Get rid of" gets through.
- **A list of tools without an owner is checked name by name.** One name too many or too few and the answer is refused. Limit: this check runs when the question contains the word "owner".
- **The calls and totals are made by rules, not by the model.** Seat use, overlap with a tool for the same job, and the path into the customer database decide each suggestion. You can overrule it. Limit: the rules know seats, not what a tool is worth to the people who use it.

![Two routing rules switched on, with the share of leads reached in time and the leads that were not](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-stack-routing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page, holds your calls and rules] --> A[FastAPI]
  A --> S[Tool audit]
  A --> R[Routing model]
  R --> P[Procedure and SKILL.md]
  S --> F[Facts for the question]
  R --> F
  F --> M[Chat endpoint, optional]
  M --> C[Answer check] --> B
  F --> W[Answer written by code] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| API | Python 3.11, FastAPI, Pydantic |
| Data | Seeded sample data in code, no database |
| Tests | pytest for the audit, routing and answer checks, Vitest for the page |

## Run it

Needs Python 3.11 and Node 22. No database.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest
python -m gtmdesk   # http://localhost:8080
```

## Technical details

- **Privacy:** your calls and rules live in the browser tab and go with each request. The server does not store them, and a reload clears them.
- **Model endpoint:** set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key or a model name. Without it, each answer is written by code and says so. The question, the facts and the visitor's forwarded address are sent there.
- **Routing model:** the time to a first call is a fixed number of hours per rule times a random factor. With the fourth rule on, a lead that would pass its time limit (SLA) gets at most the SLA plus 2 hours times the factor. A lead counts as won over when the call comes before the buyer loses patience. These are assumptions, not measurements.
- **Procedure:** its text is picked by the same settings that run the numbers. The build notes in it are a written design, and nothing connects to a customer database.
- **Limits:** a question may have 300 characters.
- **Not included:** sign-in, saved history, and imports of usage or bills.
