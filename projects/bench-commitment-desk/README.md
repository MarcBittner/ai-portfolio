# Bench Commitment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bench-commitment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Sales, Customer Success and Product want the same few engineers. A quick yes to one can
push an insurance carrier past its first renewal date. This desk tests each ask against the
whole bench, and says who could do it, what would have to move, and whose promised date would break.

**Live demo: [bench-commitment-desk-demo.tanglement.dev](https://bench-commitment-desk-demo.tanglement.dev)**

All carriers, engineers and amounts are invented.

![Four asks, and three plans for the first one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-commitment-desk/docs/screenshot.png)

## Try it

1. Read the first ask. Sales wants a proof for **Quillmoor Mutual** by 22 January, with Odalys. Under **As asked** it is on time, but two carriers lose their renewal dates and the delays cost other work $140,000. **Commit this plan** stays locked until both carriers are ticked as agreed.
2. Press **Recommended**. The same date holds with Marek and June. No promise breaks, and an internal tool slips one week for $3,000. Press **Commit this plan**.
3. Press the ask **Claims module**. The answer is **Later**. Press **What would make this a yes?** It says how many hours must leave the scope.
4. In the week-by-week table press **Caio**, then the week W1, then **Save**. The page says that a promised date will be missed. Press **Find the smallest fix**, then **Apply this fix**.
5. Press **Reset sample data**, then **Which should we take together?** It takes three of the four asks and says why the last stays out.

## What it does

| Part | What it does |
|---|---|
| Asked for this week | Each ask with its answer: yes, yes if, later, not worth it, or no |
| Three ways to take it | As asked, recommended, and with nobody moved, side by side |
| Dates in this plan | Every promised date and internal target, with the reason for each miss |
| The bench, week by week | Who works on what for 13 weeks, with leave and hours lost to switching |
| Paste an ask | Turns the text of a request into sized packages and a list of open questions |
| Your own plan | Loads your bench and your work from two pasted spreadsheets |
| House rules | Switching cost, handover hours, learner speed, shared hours and testing days |

![The recommended plan, week by week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-commitment-desk/docs/detail.png)

## How the AI is kept honest

- **The model only reads.** It names skills, customer, date and kind of work. Code sets the hours and works out the answer. The model can still leave work out.
- **A skill needs a quote.** If the quoted words are not in the request, or the request says the work is not wanted, the screen says so and drops the skill. A real quote under the wrong skill gets through.
- **Dates and customers must be in the text.** A date the model made up is ignored. Dates such as 6/1 are not read.
- **What it skips is raised.** Work the word rules find and the model leaves out becomes a question. Work neither knows goes unnoticed.
- **It works without a model.** If none is connected or it fails, word rules read the request. They know English and six skills. The screen says which of the two did it.

## Architecture

```mermaid
flowchart LR
  B[Browser: React, keeps the plan] -->|whole plan with each request| A[FastAPI]
  A --> S[Weekly schedule]
  A --> F[Search over staffing and moves] --> S
  A --> C[Spreadsheet import and export]
  A --> I[Reading an ask] --> K[Checks and sizing]
  I -.->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, httpx |
| Front end | TypeScript, React 18, Vite |
| Data | None on the server. The plan lives in the browser |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
uvicorn benchdesk.main:app --port 8080   # then open http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to a chat completions address. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Renewal dates:** offers go out a set number of days before the first renewal, after testing. Work ready one day late waits for the next month's renewals.
- **Search:** it tries the staffings of an ask at three places in the queue, then the best of them with one or two moves of other work. It stops at 9,000 plans, so on a large bench the answer may not be the best one. Taking asks together can take ten seconds, and stops at 45.
- **Privacy:** the server saves no plan to disk. It keeps recent answers, with the work they name, in memory. A pasted request goes to a model only when connected.
- **Limits:** 25 engineers, 30 committed engagements with 80 packages, six open asks. Packages finish on Fridays. Clock changes and public holidays are not modelled.
- **Tests:** schedule cases worked out by hand, and a search compared with brute force on small benches. Proof is in `docs/claims.md`.
- **Not included:** sign-in, links to a ticket or sales system, and state notice laws. You enter notice days and delay costs.
