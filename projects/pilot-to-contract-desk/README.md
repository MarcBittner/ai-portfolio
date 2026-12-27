# Pilot to contract desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pilot-to-contract-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A consultancy runs an AI pilot, gets a good score and puts it in the contract. Then the client's real cases turn out harder than the test cases.
This desk reads the pilot log, says what quality the firm can really promise, and picks the design for each kind of case that keeps the promise.

**Live demo: [pilot-to-contract-desk-demo.tanglement.dev](https://pilot-to-contract-desk-demo.tanglement.dev)**

The client, the cases and the pilot results are invented.

![The draft proposal, 92% right in the pilot and 83% on the client's own mix of cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pilot-to-contract-desk/docs/screenshot.png)

## Try it

1. Read the top. The pilot was 92% right, but handwritten scans were 5% of the pilot and are 22% of the client's cases. At the client's mix the rate is 83%.
2. Press **Find what we can sign**. You can sign 93% right with 63% handled without a person. Handwritten scans stay with people.
3. Under **What the client asks for**, tick **Handwritten scan**. No design reaches 92% now, and the page says how many test cases are missing. Press **Undo my changes**.
4. Set the share to 90%. The scans come in, and the plan fails on the half of the pilot that checks it: it backs 84%. Press **Undo my changes** again.
5. Press **Write the clause**. Add "We guarantee it." and press **Check my edits**: the check says **Stop**. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Why the pilot number does not carry over | The pilot's mix of cases beside the client's |
| What the client asks for | The rate to promise, and the cases no person may touch |
| The plan behind it | Design and hand-over level for each kind of case. Change one and it is measured again |
| Three contracts, priced | The draft, one design for all, and a design for each kind |
| Where more test cases would help | How many more cases raise what you can sign |
| The quality clause | A clause for the contract, with its checks |
| Your pilot | Your own volumes and pilot log, as CSV |

## How the AI is kept honest

- **The pilot is weighed by the client's volumes.** Each kind of case is counted apart, so a pilot full of easy cases cannot lift the promise. The limit: it knows only the kinds you list, and volumes can change.
- **One half of the pilot chooses, the other half checks.** The plan is measured on cases that had no part in the choice. The limit: a plan you tune by hand while you watch the counts loses this protection, and the page says so.
- **The promise is a floor, not an average.** It is the rate that holds in 9 of 10 worlds the checked counts still allow. The limit: it covers luck in the sample, not a system that gets worse later or a month with few cases. Both rates hold together in fewer worlds, about 8 of 10 in the sample.
- **A model may word the clause, and code decides if you see it.** It must give both rates, use no other number and avoid words such as "guarantee". If it fails, fixed rules write the clause, and the page says so. The limit: these are word checks, not legal advice.

![A plan that can be signed, with its design for each kind of case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pilot-to-contract-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Volumes and pilot log as CSV] --> T[tables.py: checks by line]
  T --> H[promise.py: two halves]
  H -->|first half| S[search for the plan]
  H -->|second half| J[measure the floor]
  S --> J
  J --> D[desk.py: prices and advice]
  D --> U[React page]
  U -->|the two rates| L[clause.py: write and check]
  L -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and statistics | Python 3.11, NumPy |
| Server | FastAPI, Uvicorn, Pydantic |
| Page | TypeScript, React 19, Vite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/pilot-to-contract-desk/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn pilotdesk.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Privacy:** the server gets your tables for each answer and stores nothing. The browser tab keeps them until it closes. The model gets the client's name, the two rates and the kinds of case, not the log.
- **Method:** each rate has a beta distribution with one right and one wrong case added. The floor is the 10% point of 20,000 draws with a fixed seed, so the same input gives the same answer.
- **Search:** it looks for the plan that saves the client most and clears the bar. A test compares it with trying each combination.
- **Model:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 calls an hour.
- **Limits:** 8 kinds of case, 5 designs and 6000 log lines.
- **Not included:** running the designs, judging the answers, sign-in, saved proposals. The log must say which cases were right.
