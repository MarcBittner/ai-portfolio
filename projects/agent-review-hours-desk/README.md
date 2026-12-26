# Agent review hours desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-review-hours-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Coding agents finish more changes than people have time to review, so reviews get hurried and bugs reach customers.
This desk says which changes a person must still look at this week, which can go out on the review agent's word,
and how many more hours a release needs.

**Live demo: [agent-review-hours-desk-demo.tanglement.dev](https://agent-review-hours-desk-demo.tanglement.dev)**

The audio plug-in team, its changes and its records are invented.

![The review week as it opens, with the repair to expect from three ways of working](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-review-hours-desk/docs/screenshot.png)

## Try it

1. Read the top. Of 25 changes 10 get a full human review, 14 can go out on the agent's word and 1 waits. The next release can freeze. Hurried reviews found 1 of 8 defects, full ones 8 of 9.
2. Press **Switch to agent version 5**. The old record does not count for a new version, so 11 changes wait and the release cannot freeze.
3. Press **Run the known-bug test**. The review agent gets 56 small changes, and you see each planted bug it caught or missed. Without a language model, fixed rules stand in and catch 21 of 42. The agent's word is then enough in three areas, and 4 changes wait. With a model the counts can differ.
4. Press **Add 1 hour for DSP lead**. The release can freeze.
5. Press **Write the update** for a text you can send to your CTO. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Repair to expect from what goes out | Compares the plan with hurrying through the queue and with trusting the agent |
| How far the word of agent version | Expected repair for each area against your limit, worked out |
| Known-bug test | The planted bug, the agent's answer and the verdict for each case |
| What happens to each change this week | Who reviews it, or why it goes out or waits |
| Reviewers and their hours | Change them; the plan follows |
| The update for your CTO | The decision needed, in plain text |
| Your data | Your changes, reviewers, areas, past reviews and test results, as CSV |

## How the AI is kept honest

- **A new agent version starts without a record.** How often the work has a defect is kept for each area. How often the agent misses one is counted for the version in use, from past reviews and known-bug tests. The limit: a small change of prompt counts only if you give it a new version name.
- **A catch must name the planted line.** Code compares the agent's line with the planted one, so flagging each change earns no catches by itself. The limit: the test has 6 bugs for each area, and planted bugs are not the same as real ones.
- **A short record cannot look perfect.** Each rate gets one extra hit and one extra miss, so no record counts as a coin toss. Changes that shipped less than 28 days ago are left out. The limit: this is a simple rule, not a full statistical model.
- **The plan is computed, not written by a model.** An integer program holds back the fewest release blockers, then the fewest changes, then loses the fewest days. Tests compare it with trying each possible plan. The limit: a large week can run out of search time, and the page then says so.

![The known-bug test, with bugs the agent caught and missed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-review-hours-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Five CSV tables] --> T[tables.py: checks by line]
  T --> R[rates.py: what the records prove]
  K[known_bugs.txt] --> V[reviewer.py: review and grade]
  V -. optional .-> M[Model gateway]
  V -->|caught and missed| R
  R --> P[plan.py: who reviews what]
  P --> D[desk.py: answer and update]
  D --> U[React page]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and planning | Python 3.11, SciPy, NumPy |
| Server | FastAPI, Uvicorn, Pydantic |
| Page | TypeScript, React 19, Vite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/agent-review-hours-desk/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn reviewhours.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Privacy:** your tables go to the server for each plan and are not stored there. The browser tab keeps them until you close it. The model sees only the known-bug cases.
- **Model:** without `LLM_GATEWAY_URL`, or when the model fails, fixed rules do the review and the page says so. `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. A model's result is kept for an hour. After a failure the model rests for 5 minutes.
- **Expected repair** is the chance of a hidden defect times the days one costs in that area. You supply the days.
- **Hurried** means less than half the planned time.
- **Limits:** 80 changes, 15 reviewers and 3000 past reviews.
- **Not included:** sign-in, links to an issue tracker or build server, saved plans. For your own agent, enter its test results in the table.
