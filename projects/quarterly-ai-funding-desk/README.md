# Quarterly AI funding desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quarterly-ai-funding-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A steering committee hears a big benefit claim for each AI project, and the projects compete for the
same few security reviewers and engineers. This desk works out how much of each claim stands up,
which projects to fund this quarter, and what happens to promises when a team loses days.

**Live demo: [quarterly-ai-funding-desk-demo.tanglement.dev](https://quarterly-ai-funding-desk-demo.tanglement.dev)**

The operator of data centers, its projects and its figures are invented.

![The answer for the quarter, with the claims taken apart and the days of each shared team](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarterly-ai-funding-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The desk funds 5 of 14 asks, and $1,008,306 a year of their benefit stands up. Sponsors claim $9,850,000 for all 14. Press **1. Record this decision**.
2. Press **2. An incident takes** 12 security days. The best plan now breaks 3 recorded promises. The box also shows how to break only one, and that this costs $31,714 in the first year.
3. Press **Keep the other promises**. Only Ticket answer assistant has to wait.
4. Press **Proposal writer**, the biggest claim, then **Fund it anyway**. No plan fits: security review is 13 days short. Press **Let go of** Proposal writer to recover.
5. Press **3. Write the committee brief**. It names the broken promise, then gives each ask its decision, reason and next step.

## What it does

| Part | What it does |
|---|---|
| From what is claimed to what stands up | Why the claimed total shrinks, in dollars |
| What the shared teams can carry | Days and funding, which you can change, and what a few more would bring in |
| Decisions for the committee | Fund, hold, merge or stop, with the reason and the next step |
| How the claim was counted | One ask from claim to first-year result, with its numbers open to change |
| How much a claim counts | The weight of an estimate, of a result with no baseline, and of freed time |
| Use your own numbers | Reads a table pasted from a spreadsheet or a CSV file |

## How the AI is kept honest

- **The plan is made without a model.** Rules and a search choose the set of asks. A model only words the reasons in the brief. The limit: the search takes 16 asks at most.
- **A model's sentence is checked before you see it.** It is refused when it holds a number that is not in the facts for that ask, or a verb that belongs to another decision. The limit: these are word checks, so a wrong reason without a number can pass.
- **The brief says who wrote it.** A label reads "Rules, no model" or "Model, checked by code", and a refused sentence shows why it was refused.
- **The same saving is not counted twice.** Two tools on one process share its hours, and a contract that ends is counted once. The limit: the desk sees an overlap only when both asks name the same process or contract.

![The incident breaks recorded promises, and the desk shows the cheapest way to break fewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quarterly-ai-funding-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps your agenda in the browser] --> A[FastAPI]
  A --> E[engine.py: count claims, try the sets]
  A --> S[sheet.py: read a pasted table]
  A --> F[brief.py: write and check]
  F -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | NumPy, scoring each set of asks |
| AI | Optional gateway, `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/quarterly-ai-funding-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn fundingdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **How a claim is counted:** process hours, times time saved, times adoption, times the cost of an hour. Only the share that leaves the budget counts, plus other yearly cash. An estimate counts 25% and a result with no baseline 50%, until you change that.
- **First-year result:** what stands up, less a year of running cost and the cost of this step. The plan has the highest total that fits the days and the funding. Must-do work goes in first.
- **Not ready:** an ask waits when it has no business owner, or when it is already running and nobody measured it. A pilot more than 60 days past its exit date with no measurement is stopped.
- **Privacy:** the server keeps no agenda. Your agenda stays in your browser. With a gateway set, the brief sends it the totals and the ask names, decisions and reasons.
- **Model limit:** 60 briefs an hour for all visitors together. After that the rules write the brief.
- **Tests:** counting and plan are checked against sums worked out by hand, the search against adding up each set.
- **Not included:** sign-in, a schedule inside the quarter, a dollar value for risk reduction, and links to finance systems.
