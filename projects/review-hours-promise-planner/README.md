# Review Hours Promise Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://review-hours-promise-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When agents write the code, careful review becomes the scarce thing. An engineering manager
has to know on Monday which promises will hold, and what to change if they will not. This app
schedules the open changes against real review hours and finds the smallest fix for the
week, must-hold promises first.

**Live demo: [review-hours-promise-planner-demo.tanglement.dev](https://review-hours-promise-planner-demo.tanglement.dev)**

The team, the promises and the changes are invented.

![Promises that miss their date, next to the plan that fixes them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-hours-promise-planner/docs/screenshot.png)

## Try it

1. Open the page. It says "4 of 5 promises miss their date". Only Ines may approve the promised work in two areas. That takes 11.1 h by Friday, and Ines has 7.5 h.
2. Press **Find the smallest fix**. Four moves keep all five, each with its cost and what goes wrong without it. Press **Apply this plan**.
3. Under **Who reads what, day by day**, press **Set away** for Ines on Wed. The line above the table now says one promise misses.
4. Press **Find the smallest fix** once more. The plan drops the pairing, keeps the promises marked **Must hold**, and says what to tell product today.
5. Set **Live arrival window** to **Must hold** and press **Find the smallest fix** again. Pairing comes back. The price is one day on **Reroute when a driver drops out**, and the panel says so.

## What it does

| Part | What it does |
|---|---|
| Promises | Promised day against landing day, with the reason |
| The smallest fix | Up to four moves, each with its cost. **Rule this out** removes one and searches again |
| Who reads what, day by day | Two weeks of review hours a person |
| Open changes | Size, risk, area and missing evidence, editable |
| Note for product | What holds, what moves and what the team changes, ready to copy |
| Worth asking in one-on-ones | Patterns in last week's reviews, each with an innocent reading and a question |
| Team, promises and the bar | Hours, who may approve what, flaky tests, reading pace |
| Use your own queue | Takes `gh pr list` JSON, a CSV or a saved plan |

## How the AI is kept honest

- **The plan uses no model.** Dates, moves and reasons come from rules that run in the browser. They are only as good as the hours entered.
- **The advice does not ask people to read faster.** Reading time comes from lines and an agreed pace for each risk level. No move skips a review. You can still change the pace yourself.
- **A move has to earn its place.** The app drops each move in turn and simulates the week again. That gives the "Without it" line. A test repeats this on 40 random weeks.
- **A model only words an opener.** Code rejects a draft with a number that is not in the data, a listed word that judges, or no closing question. It does not check the meaning, so read a draft before you use it.
- **The screen says who wrote it.** Without a model, or when a draft is rejected, a rule-based opener appears with the reason.

![After an absence: the new plan, and the promise that has to move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-hours-promise-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[gh JSON, CSV or saved plan] --> C[Checks on the values]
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
| AI | OpenAI-compatible endpoint without a key, optional |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/review-hours-promise-planner
docker build -t review-hours-promise-planner .
docker run -p 8080:8080 review-hours-promise-planner
```

Then open `http://localhost:8080`. For model drafts, set `LLM_GATEWAY_URL` with `docker run -e`, and `LLM_MODEL` if the endpoint needs a model name.

## Technical details

- **Rules:** nobody approves their own change. High risk needs an owner of the area. Missing evidence costs a second look at half the time, unless the change goes back first. A flaky test holds the merges in its area.
- **Search:** promises that must hold come first, then the others, then days late, then the least disruption. The sample tries the full set of combinations of up to four moves. A long queue combines only the moves that help most on their own, and the screen says so.
- **Privacy:** the plan stays in the visitor's browser. Only **Draft an opener** sends anything: one name and the counts.
- **Limits:** the server asks the model for at most 60 drafts an hour. A plan holds up to 200 changes, 15 people and ten working days.
- **Tests:** small weeks worked out by hand, random weeks, bad imports and a failing model.
- **Not included:** a live link to a code host, sign-in, shared plans. The paces, 45 minutes to add a missing piece of evidence and two hours to pair are assumptions, not measurements.
