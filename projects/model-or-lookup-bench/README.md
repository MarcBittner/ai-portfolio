# Model, lookup or clerk: decide each step on the client's own cases

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-or-lookup-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An engineer automating a job at a client has to decide who does each step: a language model, a plain
lookup, or the clerk who does it today. This bench replays past orders both ways, compares them with what
the clerk entered, and prices the answer.

**Live demo: [model-or-lookup-bench-demo.tanglement.dev](https://model-or-lookup-bench-demo.tanglement.dev)**

The client, its customers, orders and prices are invented. The model answers are real, recorded once.

![The plan: five steps, who does each, and one mistake made eleven times](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-or-lookup-bench/docs/screenshot.png)

## Try it

1. Press **Open this mistake**. One customer writes an old code, and both the lookup and the model enter the wrong valve 11 times.
2. Press **Test rule**. A rule for "any customer" puts 11 orders right and makes 3 wrong. Pick "Brightwater Heating", press **Test rule** again, then **Add rule**. The item step moves from the clerk to the model, with the clerk confirming.
3. Press **Check on** November. A new customer writes dates month first, so the delivery date loses its right to go in alone.
4. Press **Open this mistake**, pick "Harlow Retail Fit-out", press **Test rule** and **Add rule**. November now counts as practice.
5. Press **Check on** December. Dates go in alone again. The order number does not: two mails name only the number they replace after an order label.

## Screens

| Screen | What it does |
|---|---|
| The plan | Who does each step, the counts and prices behind it, and house rules |
| Try a mail | Runs a pasted order through the current plan and shows who answered each field |
| Client sheet | The plan in plain words, ready to copy |
| Your own numbers | The same decision for one step of the reader's project, from their counts |

## How the AI is kept honest

- **A clean run is not taken as proof.** With no mistake in 120 answers, up to 2.5% could still be wrong (one-sided 95% limit). The price uses that limit, not the count seen. The limit: it assumes next month's orders resemble the ones tried.
- **The model has to win on price.** Each step is priced four ways, from hand work to model only. The price includes mistakes, clerk time and upkeep. The limit: the prices are typed in by you.
- **A check does not pick a new winner.** A month counts as proof if the rules were fixed before it was opened. It can keep a way, change whether a clerk confirms it, or send the step back to hand work. The limit: nothing stops you reading a month elsewhere first.
- **Code checks what the model says.** A code must be in the catalogue, an order number must stand in the mail, a date must fall in the next 120 days, and item quotes must be found in the mail. What fails goes to the clerk. The limit: a wrong but plausible answer passes.
- **The screen says if a model answered.** Without `LLM_GATEWAY_URL`, or when the call fails, a lookup, text rule or word match stands in and a clerk confirms it. The limit: a connected model is not the recorded one, so a clerk confirms it too.

![Testing a rule for any customer shows the three orders it would break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-or-lookup-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds rules and prices] --> A[FastAPI main.py]
  A --> D[desk.py: plan and words]
  D --> P[plan.py: limit and price]
  D --> R[replay.py: 360 past orders]
  R --> L[readers.py: lookups and text rules]
  R --> J[recorded.json: model answers]
  D -. one pasted mail .-> M[model.py: gateway and checks]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Data | JSON files read at start, no database |
| AI | Optional OpenAI-compatible gateway: `LLM_GATEWAY_URL`, `LLM_API_KEY`, `LLM_MODEL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/model-or-lookup-bench
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn stepbench.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** rules and prices stay in the browser. The server stores no mail. A pasted mail goes to the gateway when one is set and a step needs it.
- **Recording:** a hosted language model read the 360 mails in batches, on 1 January 2027, without seeing the answers. One run does not show how answers vary.
- **Limits:** later steps are scored as if the customer and item were already settled. What the desk entered counts as right. Model calls are capped per hour (`LLM_HOUR_CAP`).
- **Left out:** writing to an order system, sign-in, and uploading a whole case file.
- **Main choice:** price decides. An accuracy target per step would hide that a wrong item costs more than a wrong date.
- **At ten times the size:** a database for cases, and one recording per model version.
- **Real mails:** they hold personal data, so a real run needs a legal basis, a deletion date and a contract with the model's host.
