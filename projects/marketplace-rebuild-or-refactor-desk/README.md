# Rebuild, refactor or leave each part of a platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketplace-rebuild-or-refactor-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new engineering leader must say which parts of a software platform to rebuild and which to
leave alone. This app makes that call for a pretend wholesale marketplace from delivery
numbers and engineers' notes, then builds a roadmap and a board memo.

**Live demo: [marketplace-rebuild-or-refactor-desk.demo.tanglement.ai](https://marketplace-rebuild-or-refactor-desk.demo.tanglement.ai)**

The company, its numbers and its notes are invented.

![The verdict, the budget and the call for each area](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-rebuild-or-refactor-desk/docs/main.webp)

## Try it

1. The page opens with 36 engineers. Ordering and the state track-and-trace connectors are rebuilds. Payments and the mobile app are refactors.
2. Click the **Catalog and search** row. A note says "I would love to rewrite this in Go", which is read as an opinion. The call is to trim unused search capacity.
3. Press **Cut to 8**. The plan shows as blocked: an audit fix finishes after the audit, and the work runs past three years.
4. Press **Write the board memo**. The line under it says whether a model or the code wrote the memo.
5. Press **Run the eval**. You see how the note reader scores, and the note it gets wrong.

## What it does

| Part | What it does |
|---|---|
| Verdict and budget | Says if the plan can be approved, with payroll, cloud bill, saving and plan cost |
| The call for each area | Six areas with their call, delivery numbers, cloud cost and SOC 2 gaps |
| Evidence | Shows the bars an area misses and its notes, with the words the reader matched |
| Roadmap | One stream of work by quarter |
| Board memo | A short memo by model or by code. It puts "trim" and "leave" areas together as cost cuts |
| How the note reader is tested | Runs the labelled notes |

## How the AI is kept honest

- **Code decides the calls.** A rebuild needs a note saying the design is the limit and at least two of three delivery numbers over their bar. No model reply reaches a call, though the note reading itself is a short list of keywords that can miss.
- **The model's quote is checked against the note.** A wrong label with a real quote is still shown.
- **Audit work goes first.** The roadmap puts the SOC 2 fixes ahead of the other work. A plan with a fix ending after quarter 2 is marked blocked. There is no approve button: the mark is a verdict.
- **The model memo is checked for figures.** The check reads digits, so signs, leading dots and numbers written as words can slip through. For a blocked plan it also looks for letters such as "blocked" or "miss", even inside another word.

![The blocked plan with eight engineers and its memo](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-rebuild-or-refactor-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented areas and notes] --> P[Plan in code]
  D --> K[Keyword note reader]
  K --> P
  A --> P
  P --> F[Memo facts]
  F -->|optional| G[Model gateway]
  D -->|one note| G
  G --> C[Memo and quote checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Fixed sample data in code, no database |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL` the memo is written by code.

```bash
pip install -e ".[dev]"
python -m pytest -q
python -m rrdesk.evaluate
uvicorn rrdesk.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Files:** `data.py` holds the areas, `notes.py` the reader, `plan.py` the calls and roadmap, `llm.py` the model calls and memo check, `api.py` the routes, `evaluate.py` the labelled notes.
- **Bars:** over 15% of changes failing, over 7 days from commit to production, or 4 or more incidents last quarter.
- **Capacity:** by default a quarter of the engineers do platform work. The page offers 36, 60 or 8 engineers.
- **Eval:** the reader gets 14 of 15 labelled notes right, and tests require at least 85%. The set is small and hand written.
- **Privacy:** there is no text box. When a model is asked, the gateway receives instructions, a visitor id, and either a sample note with the label list or the memo facts.
- **Errors:** a gateway reply of an unexpected shape can cause an error.
- **Limits:** the roadmap has no dependencies between items.
