# Studio Monday launch call

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://studio-monday-launch-call-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A studio that builds AI for brands promises launch dates before it knows how fast the AI will get good
enough. Reports stay green until the last week. This app reads the test results and the crew,
says which dates will not hold, and finds the cheapest plan that saves them.

**Live demo: [studio-monday-launch-call-demo.tanglement.dev](https://studio-monday-launch-call-demo.tanglement.dev)**

All clients, launches and numbers are invented.

![The week as it stands: three of six launch dates will not hold, and each of the three is reported green](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/studio-monday-launch-call/docs/screenshot.png)

## Try it

1. Read the top: 3 of 6 launch dates will not hold, and the producers report them green. Press **Larkmoor Grocers**. Together 92% of its cases pass, but Complaints went 65%, 70%, 70% and needs 90%.
2. Press **Find the cheapest plan**. For $63,000, 5 of 6 dates hold and one moves by three days. Each step says what breaks without it.
3. Osterfield Sport refuses the new date: press **Client says no** beside that step. The new plan costs $66,000, and now Brackwater Bank has to move.
4. Press **Client says no** there too. The plan books a freelancer, costs $76,000, and all 6 dates hold.
5. Press **Write the note**. Type "we guarantee it" into the note and press **Check my edits**: the check stops it. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Signed launches | Promised and forecast date, what the producer says, the weakest part, who gets people first |
| The cheapest plan | Changes the order of people, holds a part, has a person check a part, books freelancers, moves a date |
| Against the usual answers | The week with the earliest date first, or with two freelancers |
| If one launch needs one more test round | Which dates that would cost |
| What you can promise a new client | The earliest date a pitch can get without taking people from signed work |
| Write the note | An email to one client |
| Your data | Your launches, parts, test rounds and crew, as CSV |

## How the AI is kept honest

- **Late for want of quality is not late for want of people.** Failures in each part shrink by a steady share per round, taken from its last two steps. More than 6 rounds from the bar counts as stuck, and the page says that more people will not fix it. The limit: a new approach can beat the trend, so you can enter your own number.
- **An average may not hide a part.** Each part has its own bar. The page shows how low the true rate could be, given the cases tested. The limit: the forecast uses the measured rate, not that lower one.
- **The plan is searched, not advised by a model.** With up to six signed launches it weighs each order, hold, hand check and up to two freelancers. A test compares it with a full count. The limit: above six launches it tries fewer orders, and says so.
- **A model may word the client note, and code decides if you see it.** The note must give the right date and the held parts, use only numbers from the tests, and leave out other clients, money and guarantees. A note that fails is replaced by one from fixed rules, and the page says which you see. The limit: word checks cannot judge tone.

![The plan found, with the price of each step and what breaks without it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/studio-monday-launch-call/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Four CSV tables] --> P[parse.ts: checks by line]
  P --> F[forecast.ts: rounds to the bar]
  F --> S[schedule.ts: people by week]
  S --> L[plan.ts: verdicts, cost, search]
  L --> U[React page]
  U -->|one launch| N[note.py: write and check]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and planning | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/studio-monday-launch-call/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn launchcall.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Privacy:** planning runs in the browser and your tables stay in the tab. A note sends the facts of one launch and the other clients' names to the server, which keeps neither. The model never sees those names.
- **People:** launches are served in order, and the next one gets what is left. A stuck launch keeps its people until you hold the part or have it checked.
- **Cost** is late weeks, fee that waits, eight weeks of reviewer days and four weeks per freelancer. A launch with no date has no price.
- **Model:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 calls an hour.
- **Limits:** 12 launches. A craft is a pool: named people, skills, days off and public holidays are not known.
- **Not included:** sign-in, links to test or planning tools, saved plans, sending email.
