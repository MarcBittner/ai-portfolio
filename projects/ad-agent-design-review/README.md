# Ad Agent Design Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-agent-design-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An ad platform serves buyers and publishers who must not see each other's prices. An AI agent that reads both sides can
leak a floor price, or follow an order hidden in an ad. This app finds those paths in an agent's design, works out the
cheapest set of controls that closes them, and says which shared control to build first.

**Live demo: [ad-agent-design-review-demo.tanglement.dev](https://ad-agent-design-review-demo.tanglement.dev)**

All designs, prices, parties and costs are invented.

![A campaign troubleshooting agent that may not ship, with the leaking path marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-agent-design-review/docs/screenshot.png)

## Try it

1. The page opens on **Campaign troubleshooter: do not ship**, with 6 open paths. Click one and its path turns red in the drawing.
2. Press **Run the attack**. The log shows 8 breaches. The output scan removes prices written in digits, and the same prices come out spelled in words.
3. Press **Apply this fix**. Five controls go in and the verdict turns to **may ship**. Press **Run the attack** again: **No breach**.
4. Under **Limits**, set **Slowest path, ms** to 3000 and press Enter. Now no fix fits. The page says why: the fix needs 3,630 ms. Press **Raise it**.
5. Press **Reset sample data**, then **Build order**. **Read as the caller** comes first. Set its weeks to 20 and the order changes.

## Screens

| Screen | What it does |
|---|---|
| Design review | Open paths, the cheapest fix, the price of each other choice, the attack log and the decision record |
| Design file (on the same page) | Takes your own design as YAML, or drafts one from a team's notes |
| Build order | One team, one control at a time: which order earns most, what each step releases, what not to start |

## How the AI is kept honest

- **The model is assumed to fail.** The attack uses a stand-in that copies all it reads and obeys every order it finds. A control counts only if it holds against that. A rule in the prompt and an output scan are listed as closing nothing.
- **Two separate methods must agree.** One follows labels through the design. The other pushes planted prices through it as text and searches what comes out. A test compares them on 600 random designs.
- **The fix is the cheapest one.** The search is exact, and a test compares it with trying every combination on 60 random designs. Response time, monthly cost and reviewer hours are hard limits.
- **Failover counts.** A fallback model in another region is checked like the main one, because an outage would send household records there.
- **A model may read notes, never judge a design.** When notes become a design file, each step the model names needs a quote that is really in the notes. Rules read the same notes and put back what the model left out. The page says whether a model or the rules did the reading.

![The same design after the fix, with the attack log showing no breach](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-agent-design-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the designs] -->|design file| A[FastAPI]
  A --> F[Path finder]
  F --> P[Cheapest fix]
  P --> O[Build order]
  A --> R[Attack replay]
  A --> N[Notes to design file]
  N -.->|optional| M[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite, drawing in SVG |
| Server | Python 3.11, FastAPI, PyYAML, httpx |
| Data | None on the server. Designs live in the visitor's browser |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/ad-agent-design-review
pip install -e ".[dev]"
(cd web && npm ci && npm run build && npm test)
pytest -q
uvicorn designreview.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Each request carries its own design, so visitors cannot see each other's work and a restart loses nothing. Notes go to the model only when one is connected.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address. `LLM_MODEL` and `LLM_API_KEY` are optional. Calls stop at 40 an hour, then the rules take over.
- **Rules checked:** data shown to the wrong party, an action steered by outside text, household records leaving their region, and an agent acting alone without limit or undo. Shared memory is followed across sessions.
- **Unknown names:** a source or action outside the catalogue is treated as the worst case until the file says what it holds.
- **Cost:** first-year cost is build weeks at $6,000 plus twelve months of running cost. Response time adds up the 95th percentiles along the slowest path, which overstates it a little.
- **Build order:** tries every useful order for one team. Value counts from the week a design has all it needs, less the added running cost.
- **Limits:** the review is as good as the design file. It reads no code and no live system. Designs have at most 24 steps. One with too many possible fixes is refused after two seconds.
- **Not included:** sign-in, real connectors, rate limits per agent, retries and duplicate actions, quality testing of answers.
