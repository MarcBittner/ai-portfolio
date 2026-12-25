# Proof of Concept Scoping Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://poc-scoping-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

After a first customer call, an engineering team has loose notes and has to turn them into a small
project that can be judged. This app pulls the limits out of the notes, compares four possible designs
against them, and drafts a plan with tests the customer can mark as pass or fail.

**Live demo: [poc-scoping-desk-demo.tanglement.ai](https://poc-scoping-desk-demo.tanglement.ai)**

The customer notes are invented, and the figures for the designs are estimates, not measurements.

![Notes from a radar project turned into limits and a comparison of four designs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poc-scoping-desk/docs/main.webp)

## Try it

1. Press **Airborne radar chain in MATLAB**. Under **What discovery established** you see the limits found in the notes: 8 ms, 30 W, 10 weeks, $6k, no network and a safety standard.
2. Look at **Trade study**. Two of the four designs are out. The ground server needs a network, and the plain processor takes 4.8 times the time allowed.
3. Drag **Time to proof of concept** up to 8. The recommendation moves from the FPGA design to the GPU design. The line above the table says which changes would move it back.
4. Scroll to **Success criteria**. The customer's own 8 ms and 30 W are in the tests. Below are the open questions to test first, the scope and a week by week plan.
5. Press **A first call with little said**. The page lists six questions to ask. It still names a design, because no limit rules one out, so treat that one as a placeholder.

## What it does

| Part | What it does |
|---|---|
| Discovery notes | Three sample calls, or your own text, with a button to scope it |
| What discovery established | The limits found, and the questions still open |
| Trade study | Four designs with a verdict and the reasons, a score for each design not ruled out, and a slider per criterion |
| Proof of concept | Success criteria, short tests called spikes, interfaces, scope, weekly plan and an outline of the contract |

## Why it is built this way

- **"Too slow" and "not sure yet" are different answers.** A design that misses the time or power limit by up to 50% is marked for a spike. Beyond that it is out. Limit: cost and schedule do not rule a design out. The recommended radar design needs about 22 weeks against a window of 10, and the page says so next to it.
- **The page shows how easily the answer changes.** It moves each weight by 2, down and up, ranks the designs again and lists the moves that change the winner. Limit: it moves one weight at a time and leaves the estimates alone. A wrong estimate does not show up here.
- **The success criteria carry the customer's own limits.** Time, power and the safety standard are copied from the notes. Limit: unit cost and the deadline do not become criteria. The 20 test scenarios and the 1-hour run are standard text.
- **A missing fact becomes a question.** Up to six are listed. Limit: the notes are read by fixed patterns. In the factory sample "a 15 W budget" is missed and asked for again. A note that says "not air-gapped" is read as air-gapped.

![The sliders moved, with the changes that would flip the recommendation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poc-scoping-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|notes and weights| A[FastAPI app]
  A --> P[plan.py: criteria, spikes, weekly plan]
  P --> D[discovery.py: limits, weights, questions]
  P --> T[tradestudy.py: verdict, score, what flips it]
  T --> C[catalog.py: four designs with estimates]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Data | Four designs in `catalog.py`, three samples in `samples.py`, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/poc-scoping-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pocdesk.api:app --port 8080
```

## Technical details

- **Weights:** a criterion starts higher when the notes mention it more often, and higher again in a sentence with a word like "must". The sliders run from 1 to 8.
- **Score:** each design gets 0 to 5 per criterion, and the weights turn that into one number out of 5.
- **When nothing fits:** if a time, power or network limit rules out the four designs, the app says so and makes no plan. Notes under 40 characters are refused as too short.
- **Known gap:** with a window of three weeks or less, one row of the weekly plan shows a range that runs backwards.
- **Privacy:** there is no sign-in. The notes are sent to the app's server to build the plan and are not saved.
- **Tests:** the limits found, thin and too short notes, the network and standard rules, the criteria, weights that change the winner, and the API.
- **Not included:** measured figures, saved plans, and designs of your own. No language model is called.
