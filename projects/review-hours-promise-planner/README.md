# Review Hours Promise Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://review-hours-promise-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When agents write the code, careful review becomes the scarce thing. An engineering manager has
to know on Monday which promises will hold, and what to change if they will not. This app
schedules every open change against real review hours and finds the smallest set of changes to
the week that keeps the promises.

**Live demo: [review-hours-promise-planner-demo.tanglement.dev](https://review-hours-promise-planner-demo.tanglement.dev)**

The team, the promises and the changes are invented.

![Promises that miss their date, next to the plan that fixes them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-hours-promise-planner/docs/screenshot.png)

## Try it

1. Open the page. It says **4 of 5 promises miss their date**: only Ines may approve the promised work in two areas, and that takes 11.1 h where Ines has 7.5 h.
2. Press **Find the smallest fix**. Four moves keep all five, each with its cost and what goes wrong without it. Press **Apply this plan**.
3. Under **Who reads what, day by day**, press **Set away** for Ines on Wed. One promise misses again.
4. Press **Find the smallest fix** once more. Pairing a second approver no longer pays, so the plan drops it, keeps the promises marked *Must hold*, and says what to tell product today.
5. Set **Live arrival window** to **Must hold** and search again. Pairing comes back, and the price is now one day on another promise.

## What it does

| Part | What it does |
|---|---|
| Promises | Promised day against landing day, with the reason read from the last change to land |
| The smallest fix | Up to four moves, each with its cost. **Rule this out** removes one and searches again |
| Who reads what, day by day | Two weeks of review hours for each person |
| Open changes | Size, risk, area and missing evidence, all editable |
| Note for product | What holds, what moves and what the team changes, ready to copy |
| Worth asking in one-on-ones | Patterns in last week's reviews, each with an innocent reading and a question |
| Team, promises and the bar | Hours, who may approve what, flaky tests, reading pace |
| Use your own queue | Takes `gh pr list` JSON, a CSV or a saved plan |

## How the AI is kept honest

- **The plan uses no model.** Dates, moves and reasons come from rules that run in the browser. The same week always gives the same advice.
- **Reading faster is never advice.** Reading time comes from lines and an agreed pace for each risk level. The search can move work, stop it or teach a second approver. It cannot skip a review.
- **Every move earns its place.** The app drops each move in turn and simulates the week again. That gives the "Without it" line, and a test checks that no advised move could be left out.
- **A model only words an opener.** It gets a name and a few counts. Code rejects a draft with a number that is not in the data, a word that passes a verdict, or no closing question.
- **The screen says who wrote it.** Without a model, or when a draft is rejected, a rule-based opener appears with the reason.

![The new plan after an absence, with the promise that has to move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-hours-promise-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[gh JSON, CSV or saved plan] --> C[Checks on every value]
  C --> S[Day by day simulation]
  S --> A[Search over sets of moves]
  A --> S
  S --> U[React screen]
  A --> U
  U -->|name and counts| F[FastAPI]
  F -->|optional| M[OpenAI-compatible model]
  M --> K[Draft check] --> U
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screen | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, uvicorn |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t review-hours-promise-planner .
docker run -p 8080:8080 review-hours-promise-planner
```

Then open `http://localhost:8080`. Add `-e LLM_GATEWAY_URL=...` for model drafts, and `-e LLM_MODEL=...` if the endpoint needs a model name.

## Technical details

- **Rules:** nobody approves their own change. High risk needs an owner of the area. Missing evidence costs a second look at half the time, unless the change goes back first. A flaky test holds every merge in its area. Work that changes hands continues the next day.
- **Search:** promises that must hold come first, then the others, then days late, then the least disruption. The sample tries every set of up to four moves. A long queue combines only the moves that help most on their own, and the screen says so.
- **Privacy:** the plan stays in the visitor's browser, so visitors never see each other's data. Only **Draft an opener** sends anything: one name and the counts.
- **Limits:** the server asks the model for at most 60 drafts an hour. A plan holds up to 200 changes, 15 people and ten working days.
- **Tests:** small weeks worked out by hand, random weeks, bad imports and a failing model.
- **Not included:** a live link to a code host, sign-in, shared plans. The reading paces and the cost of rework and pairing are starting assumptions. The paces can be changed on the page.
