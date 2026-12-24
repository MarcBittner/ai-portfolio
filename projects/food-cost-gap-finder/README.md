# Food cost gap finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://food-cost-gap-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A restaurant group counts its stock and finds food missing. Some of it was never missing: an
invoice was entered twice, or a case got smaller. This app sorts the gaps into bad paperwork,
questions for a store, and losses that no record explains.

**Live demo: [food-cost-gap-finder-demo.tanglement.dev](https://food-cost-gap-finder-demo.tanglement.dev)**

The stores, prices and notes are invented.

![One week in six stores: which missing food is paperwork, and why ground beef is short](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/food-cost-gap-finder/docs/screenshot.png)

## Try it

1. Press **Check the beef fix**. The new case size closes the gap in the North stores and opens one at Airport and Lakeside, so **Make this correction** is locked.
2. Choose **North warehouse stores** and press **Make this correction**. The missing food falls from $2,354 to $1,253.
3. Press **Show the wings at Elm Ave**. Two explanations fit. Press **Read the store notes**: one note fits the counts of both stores. Press **See what this correction changes**, then **Make this correction**.
4. Press **Make the others too**. What is left is $418: one open question and three unexplained losses.
5. Press **Open the visit sheet**. It says which stores to visit and what to ask there.

## Screens

| Screen | What it does |
|---|---|
| The week | Each item in each store, the reason for its gap, and the sum behind it |
| Visit sheet | Stores in order of the dollars no paper can settle, with the question for each |
| The files | The eleven CSV files behind the week, to edit or replace with your own |

## How the AI is kept honest

- **The arithmetic uses no model.** Rules in `engine.ts` work out each gap and test each explanation through the whole ledger. The model only reads managers' notes.
- **A model's claim must be in the note.** `fault` compares the item, amount, unit, store and direction with the quoted words, and refuses plans, questions and refusals it recognises by their wording. Unusual wording can still get past it.
- **A note alone proves no transfer.** The gaps of both stores have to shrink when it is added. A delivery without an invoice has to shrink the gap as well. Otherwise the page shows the note as not counting, with the reason.
- **Two explanations that fit stay a question.** The app shows both and does not choose. A person, or a note that fits, settles it.
- **It works without a model.** Fixed rules read the notes when no model answers, and the page says which of the two did. The rules know fewer ways of saying things.

![The missing wings with two explanations that both fit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/food-cost-gap-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[CSV files] --> C[Column and value checks]
  C --> E[Rules in the browser, TypeScript]
  E --> P[Proven by papers]
  E --> Q[Questions for a store]
  E --> R[Unexplained]
  N[Store notes] --> A[FastAPI /api/read-notes]
  A --> M[Language model, or fixed rules]
  M --> K[Claim check] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screens | TypeScript, React 19, Vite 7 |
| Note reader and file server | Python 3.11, FastAPI, httpx |
| Model | An OpenAI-compatible address, optional |
| Tests | Vitest for the rules, pytest for the note reader with a small HTTP server as the model |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/food-cost-gap-finder/web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=https://your-model-address   # optional
uvicorn gapfinder.main:app --port 8080
```

## Technical details

- **Privacy:** the files stay in the browser, also after a reload. Pressing **Read the store notes** sends the notes, item names and store names to the server, and to the model if one is set. The server writes none of it to disk. It keeps up to 100 model answers in memory until it restarts.
- **What counts as proof:** a pack size needs both the invoice text and the price to agree. A double invoice needs the same number, code, cases and price. A half-posted transfer and a till name that contains a dish with a recipe count as well.
- **A shared fix is held back** when it would open a gap in a store that is in line, or make one bigger. Taking out a double invoice may uncover a gap, and that is allowed.
- **Dollars** use the usual cost in `items.csv`, not the invoice price.
- **Model settings:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 model calls an hour.
- **Limits:** one week at a time, no trim or cooking loss, and one item unit per recipe. A gap under the limit you set is not investigated unless a paper shows an error there.
- **Not included:** sign-in, a link to a till or an accounting system, and posting corrections to the books.
- **Data:** `scripts/make_sample.py` writes the sample week and names each planted error.
