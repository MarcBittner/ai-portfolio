# Can we sign this fixed price?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-ai-bid-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A consultancy often prices a data or AI project before the client has answered the questions that decide its cost.
This desk works through the possible answers and says how often the price and the date hold. It shows what to ask
first, which team change helps, and which limits to write into the contract. The screens are in English and French.

**Live demo: [data-ai-bid-desk-demo.tanglement.dev](https://data-ai-bid-desk-demo.tanglement.dev)**

All clients, people and figures are invented.

![A bid that holds in 41% of cases, with the questions to ask first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-ai-bid-desk/docs/screenshot.png)

## Try it

1. Open the page. The bid holds in 41% of cases, and the advice is **Do not sign a fixed price yet**, with three questions to ask first.
2. Under **What would help**, press **Apply** beside the line that adds a data engineer. The bid now holds in 66% of cases, and the project gets cheaper, because the others spend fewer paid days waiting.
3. Under **What we do not know yet**, press **4 to 7** source systems. The advice becomes **Sign it, with limits in the contract**, and names the limit on read access.
4. Open **Team and schedule**. The striped parts are the waiting days we pay for.
5. Open **Page for the client** and press **Write the page**, **Add a slip**, then **Check the wording**. The check stops the margin and the guarantee.
   Press **Français**, then **Rédiger la page**, for the page in French.

## Screens

| Screen | What it does |
|---|---|
| Decide | The advice, a chart of the cases, the changes that help, and the open questions |
| Team and schedule | Who works and waits when, with team size, optional work and design |
| Page for the client | A one-page proposal, checked before it may be sent |
| Bid file | The whole bid as YAML, to change or replace with your own |

## How the AI is kept honest

- **The odds are counted, not guessed by a model.** The desk schedules the project once for each combination of answers and adds up the chances. The chances themselves are the architect's judgement, and the desk cannot know if they are right.
- **People are paid while they wait.** Cost runs from a person's first task to their last. This is why one more engineer can lower the cost. A team that can work elsewhere between tasks would cost less than shown.
- **A limit counts only if the client is likely to keep it.** The desk looks for the limits least likely to be broken. If they would be broken in over 30% of cases, it advises paid discovery instead. It combines at most three excluded answers, or two when a bid has over 400 combinations.
- **A model may word the client's page, but code decides if it can be sent.** Code checks the numbers, the agreed terms, the language, and words about costs, odds or guarantees. It reads words, not meaning: a number written in letters or a false promise in other words gets past it.
- **It works without a model.** If none is connected, or its page is refused, a rule writes the page and the screen says so.

![The advice after two changes, with a limit for the contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-ai-bid-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, bid kept in the browser] -->|bid file and changes| A[FastAPI]
  A --> F[Bid file checks]
  F --> S[Schedule and cost per case]
  S --> O[Odds, questions, limits, changes]
  O --> P[Client page and its checks]
  P <-->|optional| M[Chat model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| Bid file | YAML, read with PyYAML |
| Model | A chat completions endpoint through httpx, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t data-ai-bid-desk .
docker run -p 8080:8080 data-ai-bid-desk
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **When a case holds:** the design is allowed, the last task ends by the deadline, and the team costs no more than the price less the least margin.
- **Schedule:** a role works on one task at a time and takes the first one in the file that is ready. A second person adds 80% of a person. Tasks we do get a reserve of 10% in both samples.
- **Advice:** a fixed price needs 80% of cases to hold. Discovery questions are added until we would know the answer with 90% certainty, or no useful question is left.
- **Privacy:** the bid lives in the visitor's browser and is sent with each request. The server keeps no copy. A connected model gets the terms and the questions, not our costs.
- **Settings:** `LLM_GATEWAY_URL` connects a model. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Limits:** up to 8 facts, 25 tasks, 500 combinations and 60,000 characters in a bid file. Answers are treated as independent of each other. Surprises that nobody listed are covered only by the reserve.
- **Not included:** sign-in, saved bids on the server, cloud and model bills, and holidays.
