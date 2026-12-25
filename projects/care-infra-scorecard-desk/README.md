# One table for reliability, incidents and cloud cost

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-infra-scorecard-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A manager of infrastructure teams often has outages, incident writeups and cloud bills in
separate places. This app puts them in one row per team and turns them into a quarter's plan.
A model reads the writeups. Code decides what gets funded and whether the plan can be approved.

**Live demo: [care-infra-scorecard-desk.demo.tanglement.ai](https://care-infra-scorecard-desk.demo.tanglement.ai)**

The teams, incidents, costs and engineers are invented.

![The team scorecard with error budget, incident causes and cloud cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-infra-scorecard-desk/docs/main.webp)

## Try it

1. Read the **Team scorecard**. Networking and storage are red because their error budgets are spent.
2. Press **Read incidents with the model**. Each writeup gets a cause or is left for you to pick.
3. In the table under it, choose a cause wherever the list still shows "choose…".
4. Drag **Engineer-weeks available** down to 10, and the page asks why each unfunded critical risk is acceptable. With I3 or I7 marked rollout, drag it to 40, and it asks you to name an owner for the delivery tooling work.
5. Fill in those boxes, with at least 15 characters for a reason and 3 for an owner name, and press **Approve the plan**. An approved plan appears as a YAML file.

## What it does

| Part | What it does |
|---|---|
| Team scorecard | Error budget used, incident minutes by cause, cloud cost against budget, critical risks and a grade |
| What cannot wait | Lists reliability, capacity and recovery risks, marking the critical ones |
| Read the incidents | Shows eight writeups, each with a list of causes |
| Roadmap for the quarter | Funds work within the engineer-weeks, and **explain** asks the model for two sentences |
| Approve | Lists what blocks approval, or shows the plan file |
| On-call and ownership | Flags heavy page loads and areas with a missing owner or backup |
| Check the fallback reader | Scores the keyword rules on labelled writeups |

## How the AI is kept honest

- **A cause the rules contradict goes to you.** When the model names one cause and the keyword rules name another, or none, you pick. The limit: both can be wrong the same way, and when no model is reached the rules' answer is used.
- **Code builds the plan.** Grades, critical risks, funding and the approval gate are plain functions of the data, the chosen causes, the engineer-weeks and what you type. The limit: funding is a simple greedy rule, not an optimiser.
- **An explanation gets a text check before it is marked accepted.** It looks at cited ids, figures and, where there is one, the owner's name. A rejected one is shown with the reason. The limit: it is a text match, so a wrong sentence can pass.
- **The approval request is refused while something is open.** An incident with no cause, an unfunded critical risk without a written reason, or funded work without an owner blocks it. The limit: causes and reasons come from the browser, are not stored, and are not judged for sense.

![The approval step listing what still blocks the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-infra-scorecard-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Scorecard, risks, roadmap, gate]
  A -->|writeup or facts| M[Model gateway, optional]
  M -->|label or two sentences| C[Checks and keyword rules]
  C --> A
  E --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own styles and script |
| Data | Python lists in the source. No database |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/care-infra-scorecard-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cisd.api:app --port 8000   # open http://127.0.0.1:8000
```

Without `LLM_GATEWAY_URL`, no model reads the writeups. The keyword rules supply a cause where they find one.

## Technical details

- **Grades:** red when the error budget used, as a rounded percent, reaches 100. Amber when cost is over budget, a critical risk is open or at least 75% of the budget is used. Otherwise green.
- **Critical:** an error budget at 100%, capacity with no more whole weeks left than the fix's lead time plus 2, or a recovery drill that missed its target or never ran.
- **Funding:** work that closes critical risks is tried first, then higher value per engineer-week, rounded to one decimal. An item that does not fit, or has no value, is skipped.
- **On-call flag:** at least 25 pages, or at least 10 at night, in 30 days.
- **Privacy:** the gateway receives the writeup or the item's facts, which can include an owner's name, with a visitor address from the request in `x-visitor-id`.
- **Limits:** model jobs are held in memory. There is no sign-in.
- **Endpoints:** include `/health`, `/api/state`, `/api/check` and `/api/metrics`, plus the read, explain, plan and approve requests.
- **Tests:** they include the scorecard, risks, funding, approval gate, explanation check and API with a stand-in model.
- **Not included:** real monitoring or billing data, and saving your choices.
