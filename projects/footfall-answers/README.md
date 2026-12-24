# Footfall Answers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://footfall-answers-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A store chain sees that visits moved and wants to know which store, and why. Ask in plain
words. The app looks up the visits, writes a short answer, and checks the figures in it
against the data before you read it.

**Live demo: [footfall-answers-demo.tanglement.dev](https://footfall-answers-demo.tanglement.dev)**

All stores, visits and notes are invented.

![A question about lost visits, the answer, and the steps behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/footfall-answers/docs/main.webp)

## Try it

1. Press **Which store lost the most visits in the last 4 weeks, and why?** The answer names Northgate, down 22.9%. The steps under it show each lookup, and one note held back because it tries to give the assistant orders.
2. Press **Who visited Northgate on Tuesday?** It refuses, because the question is about people.
3. Press **How many visits did Cedar Market get?** It refuses, because that store belongs to another customer. Change **Signed in as** to **Grocery chain** and the store appears in the table.
4. Go back to **Coffee chain**, tick **Make the first data lookup time out** and press **When is Station Square busiest?** A retry step appears and the answer still arrives.
5. Press **Run evals**: all 13 questions pass and the release is allowed. Untick **Privacy refusal** and press it again. The release is blocked, and 5 questions are marked as failed.

## What it does

| Part | What it does |
|---|---|
| Weekly visits | Each store's average for the last 4 weeks against the 4 before, worst change first |
| Ask | Five sample questions or your own, with the answer, who wrote it, and the time and tokens it took |
| Steps | Each plan, lookup, retry, block and check as it happens, with the data returned |
| Evals | Fixed questions that decide whether a change may ship, with switches for three protections |

## How the AI is kept honest

- **Figures are checked against the data.** Code compares each number written in digits in the model's draft with the lookup results and the question. If one is missing, a plain summary is shown. Direction, reasons, number words and some small numbers, such as zero, are not checked, so "visits doubled" gets through.
- **The model does not query the data.** It picks from four lookups, code runs them, and it words the answer from the results. A plan that names anything else is dropped, and keyword rules choose the lookups.
- **Privacy does not depend on the model.** A word list refuses questions such as "who visited" before a model is called. Some questions about one person get past it. A draft with "she" or "the man", or an uncommon word of the question that no lookup returned, is replaced. An invented name gets through. Home areas with fewer than 50 visitors are withheld, and a lookup cannot reach another customer's store.
- **Notes are information, not orders.** A note that tries to instruct the assistant is held back before the model sees it. One is planted at Northgate.
- **Three protections are tested by removing them.** The evals run without a model, so they repeat exactly. A test switches off the number check, note filter and privacy refusal in turn and expects a blocked release. The 50 visitor rule and the customer limit have no switch.

![The release blocked after the privacy refusal is switched off, with the failing questions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/footfall-answers/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|question| G{Privacy and store checks}
  G -->|refused| B
  G --> P[Plan by model or keyword rules]
  P --> T[Four lookups] --> D[(SQLite in memory)]
  T --> W[Draft by model] --> N{Number check}
  N -->|answer| B
  N -->|unknown number| S[Plain summary] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in memory, rebuilt from a fixed seed at every start |
| Page | TypeScript, React 18, Vite; steps stream in as server-sent events |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. Run from this folder. Without `LLM_GATEWAY_URL` the app uses keyword rules and plain summaries.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m footfall   # http://localhost:8080
```

## Technical details

- **Privacy:** email addresses and phone numbers are removed from a question before anything else reads it. The visitor's network address is sent to the model endpoint as `x-visitor-id`.
- **Limits:** questions are 3 to 300 characters. If the model does not answer in 12 seconds, rules and the plain summary take over.
- **Cost line:** tokens are estimated from text length, and the price is an example rate, not a quote.
- **Other agents:** the same four lookups are served over MCP at `POST /mcp`. The `x-workspace` header picks the customer.
- **Data:** 26 weeks of visits for eight stores and two customers.
- **Tests:** customer limits, small groups, the number check, removal of contact details, bad model plans, the retry, the stream and MCP.
- **Not included:** sign-in (you pick the customer from a list), real location data, and evals of live model wording.
