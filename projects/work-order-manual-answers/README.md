# What the manual says for this work order

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://work-order-manual-answers-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude](https://img.shields.io/badge/model-Claude-D97757)

A field crew has a work order, which is its job sheet. They need to know what the equipment manual says to do, and on which page. This app answers in short steps copied from the manual, and says so when the manual does not cover the job.

**Live demo: [work-order-manual-answers-demo.tanglement.dev](https://work-order-manual-answers-demo.tanglement.dev)**

The work orders and manual pages are made up. Do not follow them on real equipment.

![A work order answered in steps, with each sentence marked in its manual page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/work-order-manual-answers/docs/screenshot.png)

## Try it

1. Press **Ask the manuals** for work order 4102. You see four steps from pages 4, 7, 8 and 30, each sentence marked in its page.
2. Under **Change one thing in the manual**, pick **Take out page 7** and press **Ask again**. It reads "Not in the manuals: ask the engineer on call" and names the missing bushing step.
3. Set **Spending limit on the model for the crew's day** to **$0.02** and press **Ask again**. It is stopped before any model is called.
4. Press **Reset sample data**, pick work order **4158** and press **Ask the manuals**. No page covers a cable splice, so no model is called.
5. Pick work order **4102**, press **Ask the manuals**, then pick **Put in the newer page 8** and press **Ask again**. The torque changes from 25 to 30 foot-pounds.

## What it does

| Part | What it does |
|---|---|
| Question | One of six work orders, each with its question ready to send |
| Answer | Steps with page numbers, what is missing, who answered and what it cost |
| Pages | The pages used, with revision dates and the chosen sentences marked |
| Change and limit | Take a page out or put a newer one in, and lower the day's spending limit |
| 30 test questions | How many were answered with the right page, refused rightly or wrongly |

## How the AI is kept honest

- **Only sentences from the page survive.** A model picks sentences. Code drops any that is not a whole sentence of the named page, word for word. If none is left for the job itself, the answer is a refusal.
- **Code finds the pages.** A word search picks at most two pages for each thing the crew needs. With no page for the job itself, no model is called.
- **An old revision cannot win.** Only the newest revision of each page in the set is searched and shown.
- **The limit comes before the call.** The cost is set aside under one lock. Two requests at the same moment cannot both take the last of the budget, and a test checks this.
- **The page says who answered.** Without a live model address you see recorded answers of a Claude model, made while building, one for each prompt the app can send.

The check proves a sentence is in the page. It does not prove it is the best sentence for the job.

![A page taken out, with the missing step named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/work-order-manual-answers/docs/detail.png)

## Who runs it this way

- [Citations](https://platform.claude.com/docs/en/build-with-claude/citations): answers tied to exact text from the source documents.
- [OWASP LLM09, misinformation](https://genai.owasp.org/llmrisk/llm092025-misinformation/): retrieval from trusted sources and checks on the output.
- [OWASP LLM10, unbounded consumption](https://genai.owasp.org/llmrisk/llm102025-unbounded-consumption/): quotas and limits on model use.

## Architecture

```mermaid
flowchart LR
  B[One HTML page] --> A[FastAPI]
  A --> R[retrieve.py: newest pages]
  R --> L[budget.py: set money aside]
  L --> M[model.py: recorded or live]
  M --> C[check.py: word for word]
  C --> B
  M -. optional .-> G[LLM_GATEWAY_URL]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | BM25 word search written in the project |
| Page | One static HTML page with a small script |
| Model | Recorded Claude answers, or a chat completions gateway |
| Tests | pytest, ruff |
| Container | Docker, no database |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
cd projects/work-order-manual-answers
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m manualdesk.evaluate
uvicorn manualdesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a random cookie names your visit. Spending is kept in memory and lost on restart. A live gateway receives the question and page text.
- **Limits:** there is no typing and no upload. Anyone can press Reset, so the limit shows the mechanism and does not police a person.
- **Cost:** token counts of each recorded call at $2 in and $10 out per million, from the [public price list](https://claude.com/pricing), read 2027-01-01. The counts include the recording tool's own wrapper.
- **Live model:** set `LLM_GATEWAY_URL`. The largest possible cost is set aside first. `LLM_DAY_CAP_USD` (default 1) caps all visitors together. If the call fails, the recorded answer is shown.
- **Test set:** 30 made-up questions written together with the pages: 22 answered with the right page, 8 refused rightly, none wrong.
- **Assumption:** a crew wants the manual's own words, not a summary.
- **Left out:** uploading manuals, chat, and any action on equipment.
- **Main choice:** the model only picks sentences. The option not taken, free written steps, cannot be checked word for word.
- **At ten times the size:** search would need meaning as well as words, and the spending ledger would move to a shared database.
- **People's data:** none is collected, so no duty about personal records arises from the sample data.
