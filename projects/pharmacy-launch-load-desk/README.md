# Which launch dates can the pharmacy platform carry?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-launch-load-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A mail-order pharmacy has promised start dates to new partners. Each partner adds prescriptions, and the same
engineers must also fix the systems those prescriptions run through. This app shows which dates would leave
patients waiting, then finds an order of work that holds.

**Live demo: [pharmacy-launch-load-desk-demo.tanglement.dev](https://pharmacy-launch-load-desk-demo.tanglement.dev)**

All partners, teams and numbers are invented.

![Today's list, with the week the insurance claim step passes its limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-launch-load-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Today's list would leave 21,473 prescriptions late: **Insurance claim** passes its limit in the week of 26 Apr.
2. Press **Find a plan that holds**. No prescription is late. Two launches keep their date, two start later, and the plan earns $464,140 less than today's list.
3. Under **What this plan leans on**, press the first **Test came back at half**. The claim connection now gives half of what the plan counted on, and the regional health plan drops out of the half.
4. Press **Find a plan that holds** again. The employer program moves up to 12 Apr. Press the health plan's **Start at** button, which offers 40% on 24 May, for a small start.
5. Press **Write the note**. You get a note to the chief executive with the dates, the cost and the biggest risk.

## What it does

| Part | What it does |
|---|---|
| How these numbers are worked out | Margin, and the cost of late launches and prescriptions |
| Launch dates | Promised date, start date and the reason for each partner launch |
| Load on each step | Five prescription steps over 26 weeks, as a share of their limit |
| What this plan leans on | Which dates move if one fix gives half of what the plan counts on |
| Who is loaded, and what can wait | Weeks of work per team, and fixes this plan does not need |
| The work list, in order | Move work up or down, or type a load test result |
| Note to the chief executive | The decision in words, to copy |
| Use your own numbers | Edit the limits, teams and work, or paste a list from a spreadsheet |

## How the AI is kept honest

- **The model does not pick the dates.** The rules in `engine.py` work out the dates. A model only words the reasons in the note, and the note works without one. The limit: the rules are only as good as the limits and efforts you type.
- **Code writes the dates, the totals and the request in the note.** A model may add one reason per launch. A reason with a date, or a number not in that launch's facts, rejects the draft, and the page says why. The limit: a wrong reason in plain words passes.
- **An untested promise counts in part.** A fix without a load test counts at 70% of its expected gain, the planned AI reading of faxes included. A typed result replaces that. The limit: 70% is a setting, not a measurement.
- **Patients come before money.** The search puts a missed legal date first, then late prescriptions, then earnings, and the page shows what the safer plan costs. The limit: it stops at about 1,500 orders, so a better one can exist.

![The plan after a failed load test, with a small start for the health plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-launch-load-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps your numbers] -->|scenario and order| A[FastAPI, keeps no plan]
  A --> E[engine.py: schedule, load, search]
  A --> N[note.py: write the note, check the reasons]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional OpenAI-compatible gateway in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/pharmacy-launch-load-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest -q
uvicorn launchload.main:app --port 8080
```

Then open http://localhost:8080. `LLM_API_KEY` and `LLM_MODEL` are optional settings for the gateway.

## Technical details

- **Weekly rule:** teams spend their free time from the top of the list down. An item is ready after its build and test weeks. A launch starts in the first week from which its volume keeps the steps it uses at or under 90% of their limit until the plan ends.
- **Late prescriptions:** those not finished in the week they reach a step, first come, first served. Only the worst step counts each week: a low estimate.
- **Privacy:** your numbers stay in the browser and go to the server only to be worked out. When a model is connected, the note's facts, with launch and work names, go to it.
- **Data:** one invented pharmacy in `sample.json`. A plan covers 26 weeks and up to 20 items.
- **Tests:** hand-worked cases, a check against every order of five items, wrong model drafts.
- **Not included:** hiring, holidays, days within a week, sign-in and links to a ticket system.
