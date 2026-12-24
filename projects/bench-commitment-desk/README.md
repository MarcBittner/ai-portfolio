# Bench Commitment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bench-commitment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Sales, Customer Success and Product all want the same few engineers. A quick yes to one of them can
quietly push an insurance carrier past its first renewal date. This desk tests each ask against the
whole bench, and says who could do it, what would have to move, and whose promised date would break.

**Live demo: [bench-commitment-desk-demo.tanglement.dev](https://bench-commitment-desk-demo.tanglement.dev)**

All carriers, engineers and amounts are invented.

![Four asks, and the plan that breaks two renewal dates beside the one that breaks none](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-commitment-desk/docs/screenshot.png)

## Try it

1. Read the first ask. Sales wants a proof for **Quillmoor Mutual** by 22 January, with Odalys. Under **As asked: Odalys, first** it is on time, but two carriers lose their renewal dates and the delays cost $140,000. **Commit this plan** stays locked until both carriers are ticked as agreed.
2. Press **Recommended**. The same date holds with Marek and June, no promise breaks, and an internal tool slips one week for $3,000. Press **Commit this plan**. The other asks are checked again.
3. Press **Tidewrack Mutual: Claims module**. The answer is **Later**. Press **What would make this a yes?** to see how many hours must leave the scope.
4. In the week-by-week table press **Caio**, then **W1**, then **Save**. A promised date turns red. Press **Find the smallest fix**, then **Apply this fix**.
5. Press **Reset sample data**, then **Which should we take together?** It takes three of the four asks and says why the last stays out.

## What it does

| Part | What it does |
|---|---|
| Asked for this week | Each ask with its answer: yes, yes if, later, not worth it, or no |
| Three ways to take it | As asked, recommended, and with nobody moved, compared line by line |
| Dates in this plan | Every promised date and internal target, with the reason for each miss |
| The bench, week by week | Who works on what for 13 weeks, with leave and hours lost to switching |
| Paste an ask | Turns the text of a request into sized packages and a list of open questions |
| Your own plan | Loads your bench and your work from two pasted spreadsheets |
| House rules | Switching cost, handover hours, learner speed, shared hours and testing days |

![The recommended plan, week by week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bench-commitment-desk/docs/detail.png)

## How the AI is kept honest

- **The model only reads.** It names the skills a request needs. Hours, dates and answers come from code, so a model cannot make an ask look smaller.
- **Every skill needs a quote.** If the quoted words are not in the request, or the request says the work is not wanted, the skill is dropped and the screen says so.
- **Dates and customers must be in the text.** A date the model made up is ignored.
- **What it skips is raised.** Work that the word rules find and the model leaves out becomes a question.
- **It works without a model.** If none is connected or it fails, word rules read the request. The screen says which of the two did.

## Architecture

```mermaid
flowchart LR
  B[Browser: React, keeps the plan] -->|whole plan with each request| A[FastAPI]
  A --> S[Weekly schedule]
  A --> F[Search over staffing and moves] --> S
  A --> C[Spreadsheet import and export]
  A --> I[Reading an ask] --> K[Checks and sizing]
  I -.->|optional| M[OpenAI-compatible model]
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
(cd web && npm ci && npm run build)
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
uvicorn benchdesk.main:app --port 8080   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Renewal dates:** offers go out a set number of days before the first renewal, after testing. Work that is ready one day too late waits for the next month's renewals, so a small slip costs a whole month.
- **Search:** it tries the possible staffings of an ask at three places in the queue, then the best of them with one move of other work, then with two. It stops at 9,000 plans, so on a large bench the answer is good but not proven best. A test compares it with brute force on small benches.
- **Privacy:** the server stores no plan. It keeps recent answers in memory for speed. A pasted request goes to the model only when one is connected.
- **Limits:** 25 engineers, 80 committed packages, six open asks. Packages finish on Fridays, and the next one starts the week after. Daylight saving time and public holidays are not modelled.
- **Tests:** the schedule cases were worked out by hand. Others check that a committed plan runs exactly as it was shown.
- **Not included:** sign-in, links to a ticket or sales system, and state notice laws. You enter the notice days yourself.
