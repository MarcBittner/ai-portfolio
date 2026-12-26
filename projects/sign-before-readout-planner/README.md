# Which IT contracts to sign before the trial result

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sign-before-readout-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the head of IT at a drug company with one late-stage trial. The systems for a launch take months to choose, build and validate. Sign too early, and the money is lost if the trial fails. Sign too late, and the launch waits. This planner finds the last safe signing day for each system and says which contracts are worth the risk.

**Live demo: [sign-before-readout-planner-demo.tanglement.dev](https://sign-before-readout-planner-demo.tanglement.dev)**

The company, its systems and all prices are invented.

![The plan: which contracts to sign before the trial result, and which can wait](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sign-before-readout-planner/docs/screenshot.png)

## Try it

1. Read the top line: sign four contracts before the result, and what is lost if the trial fails. Below, **Promotional material review** is a cheap tool, yet it goes first, so that the validation lead is free for the quality system.
2. Press **Electronic batch records**. Three choices appear, each with its signing date, the money lost if the trial fails and the average cost of the whole plan. **Plan with this** forces one of them.
3. Press **The result comes 8 weeks early**. The page lists what moves. Two systems are now late, and the advice on one more validation lead turns from "Not worth it" to "Hire one".
4. Press **We hire one more validation lead**. The late systems are on time again. **Make this the plan** keeps it.
5. Press **Write the note for the CFO** and copy it. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| The plan | Shows each system with its decision, its reason and a timeline from choosing the vendor to training |
| What if | Moves the trial dates, the chance of success or the number of validation leads, and lists what changes |
| Why this date | Says if the deadline, another system or the validation lead sets the date |
| Change the estimates | Edits the weeks and prices of one system |
| Use your own dates and systems | Takes your dates and a list pasted from a spreadsheet or read from a CSV file |

## Why it is built this way

- **Dates are counted back from the deadline.** Training, validation and build come off in whole weeks, and a system that others build on must be live before they start. The limit: work is planned in one unbroken stretch per step, with no holidays or freeze weeks.
- **One validation lead is a real limit.** Two systems cannot be validated by the same person in the same week. The search compares the orders, and a list that is too long gets a warning that a cheaper plan may exist. The limit: a new lead counts as free to start this week.
- **Risk and delay are priced in the same unit.** Contract losses count with the chance that the trial fails, delays with the chance that it succeeds. The limit: this is an average. A company that could not survive the loss should look at the "Lost if the trial fails" column instead.
- **It compares meeting the date with waiting for the result.** Those are the two ends. Signing a few weeks late but still before the result is not offered.
- **You can overrule it.** The plan keeps your choice, works around it and shows what it costs.

![The three choices for one system, with the sums behind them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sign-before-readout-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Your dates and systems] --> C[Checks in model.ts]
  C --> P[Search in plan.ts]
  P --> T[Timeline and choices]
  P --> N[Note for the CFO]
  S[FastAPI] -->|page files only| B[Browser]
  B --> L
```

## Stack

| Layer | Choice |
|---|---|
| Planner and page | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest and pytest |
| Container | Docker |

## Run it

Needs Docker.

```bash
cd projects/sign-before-readout-planner
docker build -t sign-before-readout-planner .
docker run -p 8080:8080 sign-before-readout-planner
```

Then open http://localhost:8080. The tests need Node 22 and Python 3.11:

```bash
cd projects/sign-before-readout-planner
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the plan is worked out in your browser and kept in its local storage. The server sends the page and receives none of your entries.
- **Money at risk:** the first-year license, or the price of the exit clause, plus the services paid by the day of the result. Services are spread evenly over the weeks of building, validating and training.
- **After the result:** once that date has passed, the plan assumes success.
- **Being late:** a stopgap has a weekly price for a number of weeks. After that the weekly loss applies.
- **Sample dates:** counted from the Monday of the current week, so the sample does not age. Dates you enter stay as they are.
- **Limits:** up to 14 systems and three validation leads.
- **Tests:** the expected dates and sums were worked out on paper. Small random lists are also solved by trying each start week, and both must give the same cost of delay.
- **Not included:** sign-in, shared plans, contract texts, currencies other than dollars, and tax or accounting rules.
