# AI Coding Rollout and Review Hours

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-rollout-review-hours-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A software director has to decide which teams may use AI coding tools more widely. The usual failure rates mislead,
and somebody still has to read all the extra code. This app gives each team a call, widen, hold or narrow, and shows
which reviewer could help which team without hurting their own.

**Live demo: [ai-rollout-review-hours-demo.tanglement.dev](https://ai-rollout-review-hours-demo.tanglement.dev)**

All teams, people and changes are invented.

![Six teams with the advice for each, the raw and the like-for-like failure gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-rollout-review-hours/docs/screenshot.png)

## Try it

1. Look at **Billing** in the table. On raw rates its AI-assisted changes fail 1.2 points less than hand-written ones. Compared like for like they fail 9 points more, so the advice is **Narrow**. The panel below shows the four groups behind that.
2. Under **Review time**, choose **Incident senior A**, keep *Course delivery: assessments* and 2 hours, and press **Lend hours**. Course delivery goes from hold to widen, but Incident reporting drops from widen to hold.
3. Press **Find loans that cost nobody**. Two people from Mobile lend instead. Course delivery may widen, Integrations goes from narrow to hold, and Incident reporting keeps its widen.
4. Open **Billing** and pick **Hold** under **Your call**. It shows 5 hours of code a week that nobody can read. **Draft the note** stays off until you write a reason.
5. Write a reason and press **Draft the note**. The note to the CTO has a line for each team, your reason and the loans.

## What it does

| Part | What it does |
|---|---|
| Calls table | Advice, deciding reason, both failure gaps and review hours for each team |
| Team panel | Five checks with their figures, the comparison by risk and size, who reads which code area, and your call |
| Review time | Loans between teams, what they change, and who carries more reviews than they have hours for |
| Note to the CTO | A draft from your calls, worded by a model or by rules |
| The rules behind the advice | Five limits you can change |
| Use your own changes and reviewers | Paste or upload two CSV files; bad lines are named by number |

## How the AI is kept honest

- **The model never decides.** Rules make the call. A model only words the note, and code adds the reasons for going against advice itself.
- **Every number is checked.** A figure that is not in that team's own facts refuses the whole draft. So do a changed call, a missing team, or "fails less" where the data says more.
- **The screen says who wrote it.** With no model, or a refused draft, rules write the note and the page says why.
- **Like is compared with like.** Changes are matched by risk and size, then averaged with Mantel-Haenszel weights. A 90% range decides if a gap is real.
- **Review time is matched to knowledge.** Hours flow only to code a reviewer knows. A sole expert shows up as the limit, even if the team has hours to spare.

![The team panel for Billing, next to the loans of review time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-rollout-review-hours/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the plan in the browser] -->|files, limits, loans| A[FastAPI]
  A --> I[intake.py: reads the CSV files]
  I --> C[compare.py: like-for-like gap]
  I --> H[hours.py: network flow over reviewers and code areas]
  C --> R[rules.py: five checks and the advice]
  H --> R
  R --> N[note.py: facts, draft, check]
  N -->|optional| M[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| Loans | networkx, maximum flow and minimum-cost flow |
| Model | Any OpenAI-compatible address, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional: an OpenAI-compatible address
python -m uvicorn rollout.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Files, loans and calls stay in your browser and are sent with each request. With a model connected, team, reviewer and area names and the figures go to it, but your written reasons do not.
- **Advice:** a team narrows when its gap is above zero beyond chance, or when under 75% of its code can be read. It widens only if all five checks pass and there is a wider step left.
- **Time to fail:** changes merged in the last 14 days are left out of the comparison.
- **Data:** about 2,200 changes over twelve weeks, built from fixed seeds with failures placed on purpose.
- **Tests:** the comparison and the loans are checked against cases worked out by hand. A simulation of equal teams checks that false alarms stay under 7%.
- **Limits:** 6,000 changes, 80 reviewers, 10 teams and 2 MB per request. The range is an approximation and is not corrected for looking every fortnight. Who wrote a change is not adjusted for. The 25% extra code per wider step is an assumption you can change.
- **Not included:** sign-in, a live link to a code host, tool costs, and a history of past calls.
