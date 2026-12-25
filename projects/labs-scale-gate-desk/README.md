# Labs to scale gate desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://labs-scale-gate-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company has more AI pilots than people to finish them. If each one gets a yes, they all crawl.
This desk checks which pilots have proof, then plans which to stop, continue, transfer to product
or scale with the people in two hubs. It also prices a promise.

**Live demo: [labs-scale-gate-desk-demo.tanglement.dev](https://labs-scale-gate-desk-demo.tanglement.dev)**

The company, its ten AI bets and all numbers are invented.

![Ten AI bets sorted by gate decision, with twelve months of work in two hubs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/labs-scale-gate-desk/docs/screenshot.png)

## Try it

1. Read the top line. Eight of ten bets ask to go ahead, five have the proof, three can start today. The plan brings $9.1M in 12 months, against $3.2M when everyone gets a yes.
2. Open **Study report drafting**, the one everybody loves. Only 34 of 140 target writers use it. Press **Start it anyway**. The year brings $1.2M less, and a table shows which bets moved and by how much.
3. Press **Back to the gate's decision**. In **The lead's update** change `34` to `90` and press **Read the update**. The fifth proof is in, and the decision becomes Scale.
4. Press **Reset sample data** and look at **Who to hire next**. One more validation engineer in the East hub is worth $395k. One more agent and app engineer is worth nothing.

## What it does

| Part | What it does |
|---|---|
| Gate decisions | Five proofs per bet, one decision, and a place in the next 12 months |
| Start it anyway | Forces a bet in, plans again, and shows who pays for it |
| Read the update | Turns a lead's text into evidence, with the sentence behind each number |
| Where the people are | Six pools, by hub and skill, with the months in which nobody is left |
| Who to hire next | The gain from one more person in each pool |
| Gate rules | Five limits you can change |
| Use your own bets | The same check and plan for your own table |

## How the AI is kept honest

- **The model reads, code decides.** A model may only copy evidence out of an update. The gate rules and the plan are plain code.
- **A number counts only with its sentence.** The quote must stand in the update, and the numbers must be the ones in it. The whole sentence is checked for a "not". A hope, a forecast or a refusal is no proof. The check knows common English wordings only and can misread an unusual one, so it shows its quotes. Evidence columns in your own table count as you fill them in.
- **Volunteers are not users.** From an update, weekly use counts only when the sentence names the target users. The target for the result was set at the start, and an update does not move it.
- **Without a model, plain rules read the text.** The page says which of the two was used.
- **A promise has a price.** The desk plans the year with and without it. Unproven bets count for 35% of their benefit, a guess you can change.

![A promised bet, its missing proof, and the bets that move because of it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/labs-scale-gate-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|the bets and people| A[FastAPI]
  A --> R[Update reader]
  R -.->|optional| L[Language model]
  R --> C[Quote check]
  C --> B
  A --> G[Gate rules]
  G --> P[Integer program]
  P --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, uvicorn |
| Planning | SciPy `milp` over bets, hubs, start months and shared services |
| Front end | React 18, TypeScript, Vite |
| Tests | pytest and Vitest |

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
python -m uvicorn gatedesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no portfolio. The page sends it with each question, and your browser remembers it until the reset. An update goes to the model only when one is connected.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, with `LLM_API_KEY` and `LLM_MODEL` if it needs them.
- **The plan:** work starts in the first six months. A build that waits or changes hub needs one month more, to get back into the work. Live products keep the people who run them. A shared service is built once, or copied inside a bet when that is faster.
- **The comparison:** "yes to everyone" starts all bets in their own hub, copies missing services, and splits each pool in proportion to what is asked.
- **Your table:** at most 20 bets. A wrong line gets its number and the reason. People can be changed on the page, shared services cannot.
- **Limits:** two plans are computed at a time. A search that is cut short says so.
- **Tests:** gate rules and plans are checked against cases worked out by hand, and 12 random portfolios against a full search of all combinations.
- **Not included:** sign-in, links to a project tracker, names of people, salaries, and a forecast of the benefit itself.
