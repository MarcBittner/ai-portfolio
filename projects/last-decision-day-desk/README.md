# Last decision day

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://last-decision-day-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Each team reports green, and the launch is late anyway, because another team slipped. This desk
follows the work across teams and tells a program manager which launches will miss their date,
who can still save them, and the last day on which that decision helps.

**Live demo: [last-decision-day-desk-demo.tanglement.dev](https://last-decision-day-desk-demo.tanglement.dev)**

The program, its ten initiatives and all numbers are invented.

![Eight of ten initiatives report green, five will be late, and four decisions with their last day](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/last-decision-day-desk/docs/screenshot.png)

## Try it

1. Read the top. 8 of 10 initiatives report green, 5 will miss their date, and 4 can still be saved. The first decision is due by Wednesday 13 January.
2. Press **Let a week go by**. Two launches can no longer be on time, and the page names the day that was missed. Press **Undo**.
3. Press **They said yes** under **Lend the spare reviewer to the review of agent access**. The coding agents are back on time. There is only one spare reviewer, so the voice recordings need an outside one.
4. Under **All initiatives** open **Suggested support answers** and press **Read the update**, then **Take into the plan**. Support is still on time, but the **Booking assistant** in another unit now waits for it, and one more decision joins the list.
5. Press **Copy message** on a decision, or **Copy Monday report** for the whole picture.

## What it does

| Part | What it does |
|---|---|
| Get these decisions, in this order | Who has to decide what, by which day, and what it saves |
| What waiting costs | The bill for each of the next 14 working days, if no decision comes before it |
| All initiatives | Reported status beside the forecast, and the team that holds the launch |
| Read the update | Finds new dates in a lead's text, for you to accept |
| Use your own program | The same answers for your own two tables |

## How the AI is kept honest

- **The model only reads updates.** It proposes a date and the sentence it came from. The forecast and the advice are plain code.
- **Code reads the sentence again.** A proposed date is kept only when the rules find the same date in the same sentence. Unusual wordings are therefore left out.
- **A person takes the news in.** The text you read changes the plan only when you press **Take into the plan**. Code then checks that the plan can end the work on that date.
- **"A few days late" is not a date.** The page then says which team to ask for one. Open **Machine fault alerts** to see it.
- **It works without a model.** Plain rules read the text, and the page says which of the two answered.

![A week later: two dates are lost, and the page names the day that went by](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/last-decision-day-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Plan and decisions in the browser] --> E[Day-by-day forecast]
  E --> S[Search over sets of decisions]
  S --> D[Last day for each decision]
  U[Weekly update] --> A[FastAPI reader]
  A -.->|optional| L[Language model]
  A -->|date and sentence| Y[You accept it] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Forecast and advice | TypeScript, in the browser |
| Screen | React 18, Vite |
| Update reader | Python 3.11, FastAPI, httpx |
| Tests | Vitest and pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn lastday.main:app --port 8080
```

## Technical details

- **Forecast:** work starts the working day after its inputs are done. Weekends are skipped, public holidays are not known.
- **Three kinds of decision:** cut takes days away from what is left, help makes the work faster, skip does not wait for an input. Each has a lead time and a price.
- **Which decisions:** the desk tries each allowed set and keeps the one with the lowest sum of delay and price. If saving a date costs more than the delay, it says so and gives the new date.
- **The last day:** the decisions move one day later in turn, until a date that they save would be lost. So the last days hold together, when two decisions share the same slack.
- **Limits:** 20 initiatives, 100 tasks and 8 decisions. The effect of a decision is your estimate, and people shared between teams are not modelled apart from "only one" resources.
- **Privacy:** the program stays in your browser. Only the text of an update and the names of the work around it are sent. The server keeps neither, but passes both to the model when one is set.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, with `LLM_API_KEY` and `LLM_MODEL` if it needs them.
- **Tests:** forecasts, last days and sets of decisions are checked against cases worked out by hand.
- **Not included:** sign-in, links to a project tracker, sending messages, and several people working on one plan.
