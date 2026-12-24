# Proven AI Hours Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://proven-ai-hours-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams tell the person who runs AI training how many hours AI saves them. Leaders do not believe
the total, and the next training hours go to whoever claims most. This app checks each claim
against the team's work log, then plans the next four weeks around what holds up.

**Live demo: [proven-ai-hours-planner-demo.tanglement.dev](https://proven-ai-hours-planner-demo.tanglement.dev)**

The company, its teams and its work log are invented.

![850 claimed hours shrink to 179 that hold up, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proven-ai-hours-planner/docs/screenshot.png)

## Try it

1. Press **Check the largest claim**. Broker email replies claims 240 hours. Regular users did get faster, but so did colleagues without AI. None of it is proven.
2. Press **See the plan**. The plan uses 16 of your hours and expects 67 back every four weeks.
3. Renewal quote comparison has a good pilot, but its connector is still in review. Tick the three checks and press **Finish the review**. The plan changes to 133 hours back, and other work moves to **Not now**.
4. Set Broker email replies to **Do it anyway**. The page says what your choice gives up.
5. Press **Write the note for leaders**, then **Write the note**. It lists what works, what is not counted, and whether the seats pay for themselves. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| What holds up | The claimed total, each step that shrinks it, and a result for each claim. You set what counts as a regular user |
| Next four weeks | The best mix of training, clinics and stops for the hours you have, with a reason for what waits |
| Note for leaders | A short text with the figures, the plan and the cost of the seats |
| Your own data | Two tables to paste, open as a file or edit. A wrong line is named with its number |

A claim opens a page with the people, the averages and the sum behind its result.

## How the AI is kept honest

- **A saving is a difference between two groups.** Regular users are compared with colleagues on the same work who have not used AI, before and after the start. This does not remove the effect of who chose to use AI.
- **Work that comes back counts against the claim.** Time is divided by finished items, so quick drafts that are sent back can end up as a cost. This relies on the log recording what was returned.
- **Weak proof counts as zero.** The 90% range must leave out zero, and each group needs 5 people. A real but small saving can be missed this way.
- **The model writes sentences, code writes the figures.** The model puts marks where numbers belong. A draft with a digit or a number word of its own, a missing task or a saving without proof is replaced by a fixed text, and the page says so. The check reads words, not meaning, so read the note before you send it.
- **A connector in review blocks training.** Even "Do it anyway" does not lift it. The three checks are your word; the app does not inspect the connector.

![The check behind one claim: both groups got faster](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/proven-ai-hours-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Claims and work log] --> R[Rules in the browser]
  R --> P[Planner in the browser]
  P -->|totals and names| F[FastAPI]
  F -->|sentences with marks| M[Model, if connected]
  F --> C[Check, fill in figures] --> N[Note for leaders]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Model | An address that speaks `/v1/chat/completions`, set in `LLM_GATEWAY_URL` |
| Tests | Vitest for the rules, pytest for the note and the server |

## Run it

Needs Docker.

```bash
cd projects/proven-ai-hours-planner
docker build -t proven-ai-hours-planner .
docker run -p 8080:8080 proven-ai-hours-planner
```

Then open port 8080. To connect a model, pass `LLM_GATEWAY_URL` to the container, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Privacy:** the work log stays in the browser tab. The note sends totals, averages, and the names of work and teams to the server, and to the model if one is connected. The server does not store them.
- **The range:** a 90% interval for the difference of two averages with unequal spread (Welch), one value per person.
- **The plan:** it compares the mixes that fit your hours and keeps the highest total. Gains use the cautious end of each range.
- **Assumptions:** the share that returns after a clinic is your guess. New users are assumed to save as much as today's regular users.
- **Limits:** 20,000 log lines, 2 MB a table, 40 tasks. Model calls stop at 300 a day, then the fixed text is used.
- **Data:** the sample is generated from a fixed seed in `web/src/sample.ts`. Settings live in the tab's session storage and end with it.
- **Not included:** sign-in, a live link to assistant accounts or work systems, history between months.
