# Fund, hold or stop desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-hold-stop-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A head of technology has more requests than engineers. The CEO wants a new feature, a system
keeps failing, and three AI pilots claim big savings. This desk works out what to fund, hold
or stop this quarter, and what each yes would push out.

**Live demo: [fund-hold-stop-desk-demo.tanglement.dev](https://fund-hold-stop-desk-demo.tanglement.dev)**

The company, its teams, incidents and pilots are invented.

![The decisions, grouped by fund, hold and stop, beside each team's weeks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-hold-stop-desk/docs/screenshot.png)

## Try it

1. Under **Start here**, press the first button: the CEO wants **Instant offers for brokers**. It cannot be done this quarter: the database fix has to be finished first. The plan does that fix now and the feature next quarter.
2. Press **Check the AI pilot's numbers**. The claim is $1.10M a year, and the pilot backs $372k. Change **Cases with a mistake** with the tool from 14 to 40 and press Enter. The call for the **AI bank statement reader** turns to "Stop". Press **Undo**.
3. Press the third button, **Lose two** Platform engineers. A job with a fixed date no longer fits. Press the first way out, **Move 1 engineer from Data and AI to Platform**, and the plan fits again.
4. Press **Read the note to the CEO**. It lists the calls, the reasons and the price of a yes. Press **Copy the note**.

## Screens

| Screen | What it does |
|---|---|
| Decisions | Each request with its call, the reason, the claimed and the counted value, and the price of a yes |
| Lost time | Incident hours by where they showed and what caused them, with the work that would remove each cause |
| Note to the CEO | The plan as text, ready to edit and copy |
| Your data | Four tables to paste, load or edit: work, teams, incidents and AI pilots |

## Why it is built this way

- **Repairs compete with features in the same sum.** A repair gives engineer weeks back next quarter, and that can make room for a bigger job. The plan looks for the best mix over two quarters. The limit: it plans two quarters only, and a repair's percentage is your estimate.
- **A claim is not a value.** An estimate counts at 50%, which you can change. A pilot counts at the low end of its measured range, after mistakes and tool cost. The limit: the range assumes that the cases were shared out fairly between the two sides, and saved staff time is counted as money.
- **A yes has a price.** The desk plans again with the job promised and shows the difference and what moves. The limit: prices are shown only while the plan fits.
- **When the plan breaks, the ways out are tested first.** Each one offered was planned again and fits, and the cost of a contract engineer comes off the plan. The limit: it tries single changes, not pairs.
- **The plan is searched, not ranked.** Tests compare it with a full search on 150 random companies. The limit: a search is cut off after 100,000 steps, and the page then says that a better plan may exist.

![A broken plan with its tested ways out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-hold-stop-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: built files and health] --> B[React page]
  T[Four CSV tables] --> C[csv.ts: checks]
  C --> E[engine.ts: plan, prices, ways out]
  E --> X[explain.ts: reasons and note]
  X --> B
  B <--> L[(Browser storage)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Planning | Branch and bound in TypeScript, in the browser |
| Server | Python 3.11, FastAPI, Uvicorn, for the built files and `/health` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/fund-hold-stop-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
PYTHONPATH=src python -m uvicorn fundhold.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** your tables stay in this browser's storage until you press **Reset sample data**. The page's security policy blocks requests to other addresses from its scripts.
- **Value:** value earned after a job is finished, less cash and engineer time, over 12 or 24 months. Repairs count the engineer weeks and the hours of stopped funding they save.
- **Limits:** 14 requests, 8 teams and 2,000 incident lines. A team's engineers are treated as interchangeable. A two-quarter job uses half its weeks in each.
- **Pilot range:** a normal approximation with a 1 in 20 chance that the true saving is under the low end. Fewer than 30 cases on a side count for nothing.
- **AI:** no model is called. The calls and the note come from fixed rules.
- **Not included:** sign-in, shared plans, links to ticket or incident systems, and hiring.
