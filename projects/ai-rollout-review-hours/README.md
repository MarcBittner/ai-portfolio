# AI Coding Rollout and Review Hours

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-rollout-review-hours-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A software director has to decide which teams may use AI coding tools more widely. The usual change failure rate
misleads, and somebody still has to review the extra code. This app advises widen, hold or narrow for each team, and
shows which reviewer could help another team without hurting their own.

**Live demo: [ai-rollout-review-hours-demo.tanglement.dev](https://ai-rollout-review-hours-demo.tanglement.dev)**

All teams, people and changes are invented.

![Six teams with the advice for each, the raw and the like-for-like failure gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-rollout-review-hours/docs/screenshot.png)

## Try it

1. Press the blue button, **See why** Billing should narrow. On raw rates its AI-assisted changes fail 1.2 points less than hand-written ones. Compared like for like they fail 9 points more.
2. Press **See who has review time to lend**, choose **Incident senior A**, keep *Course delivery: assessments* and 2 hours, and press **Lend hours**. Course delivery may now widen, but Incident reporting drops to hold.
3. Press **Find loans that cost nobody**. Two people from Mobile lend instead. Course delivery may widen, Integrations moves up to hold, and Incident reporting is unharmed.
4. In the Billing panel pick **Hold** under **Your call**. It shows 5 hours of review a week that nobody covers. **Draft the note** stays off until you write a reason.
5. Write a reason and press **Draft the note**. The note lists each team, your reason and the loans.

## What it does

| Part | What it does |
|---|---|
| Table of teams | Advice, reason, failure gaps and review hours |
| Team panel | Five checks, the comparison, who reviews what, and your call |
| Review time | Loans between teams, what they change, and who is overloaded |
| Note to the CTO | A draft from your calls, worded by a model or by rules |
| The rules behind the advice | Five limits you can change |
| Use your own changes and reviewers | Paste or upload two CSV files. Bad lines are named |

## How the AI is kept honest

- **The model never decides.** Rules advise and you make the call. A model only words the note. Code adds your reason for going against the advice.
- **Numbers in the draft are checked.** A figure that is not in that team's own facts refuses the whole draft. So do a changed call, a missing team, a wrong gap, or "fails less" where the data says more. The rest of a sentence is not checked, so read it before you send it.
- **The screen says who wrote it.** With no model, or a refused draft, rules write it and the page says why.
- **Like is compared with like.** Changes are matched by risk and size, then averaged with Mantel-Haenszel weights. A gap counts as real when its 90% range stays above zero. Authors are not adjusted for.
- **Review time is matched to knowledge.** Hours flow only to code a reviewer knows. A sole expert shows up as the limit, even if the team has spare hours. The areas you list for a person are taken as given.

![The team panel for Billing, next to the loans of review time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-rollout-review-hours/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|files, limits, loans| A[FastAPI]
  A --> I[intake.py: reads the CSV files]
  I --> C[compare.py: failure gap]
  I --> H[hours.py: hours to code areas]
  C --> R[rules.py: advice]
  H --> R
  R --> N[note.py: facts, draft, check]
  N -->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| Loans | networkx, and a search over the teams that could widen |
| Model | Optional: an address that answers `/v1/chat/completions` without a key, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 or later and Node 22.

```bash
cd web
npm ci && npm run build && npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional
export LLM_MODEL=         # optional
python -m uvicorn rollout.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Your entries stay in your browser and are sent with each request. A connected model gets the names of teams, reviewers and areas and the figures, not your written reasons.
- **Advice:** a team narrows when its gap is above zero beyond chance, or when under 75% of its code can be reviewed. It widens only if the five checks pass.
- **Time to fail:** changes under 14 days old are not compared.
- **Data:** about 2,200 changes over twelve weeks, built from fixed seeds with most failures placed on purpose.
- **Tests:** the comparison and the loans are checked against cases worked out by hand. A simulation of equal teams checks that false alarms stay under 7%. Random groups check that suggested loans take no hours a team needs.
- **Limits:** 6,000 changes, 80 reviewers, 10 teams and 2 MB per request. The range is approximate, not corrected for looking every two weeks. The 25% extra code per wider step is an assumption you can change.
- **Not included:** sign-in, a link to a code host, tool costs and past calls.
