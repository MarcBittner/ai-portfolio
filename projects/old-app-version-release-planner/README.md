# Old App Version Release Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://old-app-version-release-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A website changes in minutes, but phones keep an old app version for weeks. When the API or the AI
assistant starts to answer in a new way, a screen on those phones can break. This app shows a head of
engineering who would be hit, and picks a way out for each change inside the days the teams have free.

**Live demo: [old-app-version-release-planner-demo.tanglement.dev](https://old-app-version-release-planner-demo.tanglement.dev)**

The product, its users and all figures are invented.

![Five changes against seven app versions, with a decision for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-app-version-release-planner/docs/screenshot.png)

## Try it

1. Read the two boxes. Shipping all five **as asked** costs 16.5% of app users a screen. **The advised plan** stays at 2.9%, under the limit of 3%.
2. Press **Show the change that hits most people**. It opens **Assistant answers with recipe cards**. Five app versions crash on the new answer type. The table prices each way out.
3. In the **Thursday check**, press **Stalled at 45%**. The server change is held, and the change gets a new date. Press the button **Reached** 92% and the server may change.
4. Press **Back to Monday**, then the minus beside **Mobile days free** twice. The patch no longer fits.
5. Under **Use your own data**, edit **Response after the change, JSON** and press **Use this change**. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Week of | Marks which app versions break, with one decision per change |
| Its ways out | Compares ship now, keep the old response too, patch old apps first, wait, and leave out |
| Thursday check | Holds or releases the server change by the share of phones that have the patch |
| Where one more day would help | Finds the team where one to three more days change the plan |
| Force an update instead? | Prices a forced update below a version, with the people it loses |
| How fast old versions leave | Forecasts users per version from the weekly counts |
| Tell the others | Writes a note for colleagues outside engineering |
| Use your own data | Takes a change, a table of users per version, or the whole plan as JSON. An endpoint that no version lists is marked as not checked |

## How the AI is kept honest

- **The rules decide, not the model.** The planner picks the decisions before a model is asked. A model may only word the reasons in the note.
- **Each sentence is checked alone.** One with a figure in digits that is not in that change's facts is replaced by the rule-based reason, and the page lists it. So is one that contradicts the decision in a few known phrases. A wrong reason without a figure can still pass.
- **The page says who wrote the note.** Without `LLM_GATEWAY_URL`, or when the model fails, the rules write it and the page says so.
- **New assistant answers are treated like an API change.** Each app version lists the answer types it knows, and whether it skips or crashes on others. That list is typed in, so it is only as good as the team keeps it.

![A stalled patch holds the server change and sets a new date](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/old-app-version-release-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Next.js page, plan kept in the browser] -->|whole plan as JSON| A[FastAPI]
  A --> C[Contract check: response against what each version reads]
  C --> P[Planner: forecast, ways out, search]
  P --> B
  P --> N[Note] -->|optional| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Next.js 16 as a static export, React 19 |
| Server | Python 3.11, FastAPI, Pydantic, NumPy |
| Model | Optional, through a chat completions endpoint with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t old-app-version-release-planner .
docker run -p 8080:8080 old-app-version-release-planner
```

Then open http://localhost:8080. The tests need Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the plan stays in the visitor's browser. The server gets it with each request and stores nothing. Two visitors cannot change each other's plan. With a model connected, the note's facts are sent to it.
- **The sum:** weekly worth, minus people who lose the screen times their weekly loss, minus days of work. The page says when the search stopped early.
- **Forecast:** people who can update leave a version at its average weekly rate. If the last weeks were slower, more people stay than forecast. Phones that cannot update stay.
- **The limit:** counts each person once, across all changes and weeks of the plan.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. Calls stop at 200 a day for each running server.
- **Tests:** the planner cases carry their hand-worked sums.
- **Limits:** up to 8 changes and 12 app versions. The money figures are the reader's estimates. Later weeks are assumed to have the days a waiting change needs. Changes do not depend on each other.
- **Not included:** sign-in, a link to an app store, analytics or patch service, and sending the note.
