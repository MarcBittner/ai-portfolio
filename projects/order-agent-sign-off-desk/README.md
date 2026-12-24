# What may the order agent book without a person?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-agent-sign-off-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A finance team gets customers' purchase orders by mail, and an AI agent could book them.
Someone has to decide which ones it may book alone.
This desk replays the agent on past orders, prices each check, tests the choice on months it was not made on, and writes the memo for the sponsor.

**Live demo: [order-agent-sign-off-desk-demo.tanglement.dev](https://order-agent-sign-off-desk-demo.tanglement.dev)**

The company, its customers and the orders are invented.

![The first line: 90 of 240 orders booked alone, and what each check is worth](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-agent-sign-off-desk/docs/screenshot.png)

## Try it

1. Open the page. With the careful line the agent books 90 of 240 orders alone, none wrong. The first year does not pay for the build.
2. Press **Drop the 2 checks that caught nothing**. Now it books 139 alone, still none wrong. The value limit is one of the two, so the largest is now worth $93,765.
3. Press **Try it on October**. Two bookings are wrong. Open **Orders** and press one: the customer has two accounts in finance, and the agent took the old one.
4. Press **Switch on: The customer has one account in finance**. October is clean, but it helped to set the line, so it proves nothing now.
5. Press **Try it on November**. It holds. The advice is a person confirming the next 101 bookings first. Press **Read the memo**.

## Screens

| Screen | What it does |
|---|---|
| Checks | Each check with the mistakes only it stops, the hours it wastes, and the costs behind the verdict |
| Orders | The orders booked wrongly, handed over or booked alone, each next to the quote and the desk's own booking |
| Read an order | Change an order or paste one, and see who books it and why |
| Memo | One page for the sponsor: decision, return, evidence, what stays with people |
| Your own log | The same test for another agent, from a CSV of its past cases |

## How the AI is kept honest

- **The model only copies, code decides.** Code looks each word up in the order, refuses what is not there, compares the order with quote and account, and decides. A word copied from the wrong place in the order can still pass.
- **A month counts as proof once.** The page notes which line met a test month first. Change the line or its reader, and that month is no proof. This memory is in the browser, so a reset clears it.
- **No mistakes is not the same as safe.** 48 clean bookings show only that fewer than 6.1 in 100 are wrong. Accepting 2 in 100 takes 149 clean ones, so a person confirms until then. This assumes the coming orders are like the past ones.
- **Checks are judged by what rests on them alone.** Two checks that stop the same mistake both look useless. The tool drops one, then counts again.
- **It works without a model.** Rules read the tables, mails and portal exports. Orders written as a letter go to a person, and the page names the reader.

![October: the agent books on the wrong one of two accounts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-agent-sign-off-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, line and log kept in the browser] --> A[FastAPI]
  A --> R[Rule reader]
  A <-->|optional, contacts removed| M[Chat model]
  R --> W[Words found in the text]
  M --> W
  W --> C[Checks against quote, account and earlier bookings]
  C --> D[Compared with the desk's booking]
  D --> L[Line, verdict, money, memo]
  O[CSV of another agent] --> L
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| Model | A chat completions endpoint through httpx, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t order-agent-sign-off-desk .
docker run -p 8080:8080 order-agent-sign-off-desk
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Money:** hours come from the minutes the desk logged for each order, scaled to a quarter. A handed-over order saves nothing. The costs are assumptions you can change under **Costs and limits**.
- **Confidence:** the limit is the exact one-sided 95% limit for a share (Clopper-Pearson).
- **Wrong booking:** account, items, quantity, price, currency, start date or payment days differ from what the desk booked, or the desk did not book.
- **Privacy:** the server stores nothing a visitor sends. Before a model reads an order, mail addresses, phone numbers with a country code, bank numbers and contact lines are removed. A name elsewhere in the text is not found.
- **Settings:** `LLM_GATEWAY_URL` connects a model. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Data:** 400 orders from `tools/make_sample.py` with a fixed seed. October's trap is planted.
- **Large orders:** the test counts wrong bookings, not their size. A value limit under **Checks** keeps large ones with people.
- **Limits:** an own log holds up to 5,000 cases and 20 checks. Dates like 03/04/2026 are read month first in dollar orders.
- **Not included:** sign-in, a link to a real sales or finance system, and booking itself.
