# Basket orders that stay correct when things break

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

If software helps place investment orders, a timeout or a crash must not buy the same shares
twice. Here you type a belief, get a basket of companies, approve it, and send paper orders
to a broker that fails on purpose.

Every company, price and dollar is invented. This is not investment advice and nothing
connects to a real broker.

![A basket with weights and the order buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thesis-basket-runner/docs/main.webp)

## Try it

1. Start it as in Run it. Press **Sample: one that must be refused**, then **Build the basket**. Code refuses it before any model is called.
2. Press **Sample: power for AI**, then **Build the basket**, then **Approve this basket**.
3. Press **Run: process crashes mid-order**. The page also shows what a plain retry loop does with the same faults: duplicate orders and more money spent than the budget.
4. Press **Resume / run again**. The order that went through unrecorded is found at the broker and not sent again.
5. Press **Run the next weekday check** twice. The second one brings news about a holding and proposes a rebalance that waits for you.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Take and basket | Turns a belief into three to six companies with weights, or refuses it |
| Paper orders | Places paper orders from a $10,000 account under a chosen fault and shows the order journal |
| Weekday check | Moves invented prices and holds, trades a little, or asks you |
| Eval | Scores the planning rules and replays 500 random fault sequences |

## How the AI is kept honest

A model is optional. Without one, keyword rules pick the companies.

- **The model proposes, code decides.** Code drops unknown companies, sets the weights and caps each at 30% when the basket is built. Prices can later push a holding past the cap.
- **Approval is for one exact basket.** Orders need an approval that matches the fingerprint of the current weights. There is no sign-in behind it.
- **Unknown is not failed.** Before sending an order a second time, the runner asks the broker whether it already exists. If the broker cannot answer, the run stops.
- **The weekday check has a small mandate.** When a holding drifts more than 4 points, a rebalance of up to 5% of the account runs by itself. A bigger one, or news, waits for you.
- **Outside agents have no order tool.** The MCP endpoint at /mcp offers only propose_take and get_take.

![A crashed run next to what a plain retry loop would have done](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thesis-basket-runner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  A[Outside agent] -->|MCP| S
  S --> P[Planner rules]
  P -->|optional| M[Model gateway]
  S --> E[Executor and journal]
  E --> K[Paper broker]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node, no runtime libraries |
| Page | One static HTML page |
| Data | Held in memory |
| AI | A chat endpoint behind LLM_GATEWAY_URL, not needed to run |
| Tests | The Node test runner and an evaluation gate |

## Run it

Needs Node 22.6 or newer. Run this from the project folder.

```bash
npm ci
npm start   # http://localhost:8080
```

Run npm test and npm run eval to check it.

## Technical details

- **Order journal:** the orders of a run are written down before the first one is sent. Each gets an id from the run, symbol and side, and three attempts per pass.
- **Refusals:** pattern rules block some wordings of promised returns, trading on margin, short selling and attempts to change the rules. Other wording gets past them.
- **Eval:** the planner rows run without a model, so they score the code rules. The fault rows count runs with a duplicate order or a journal mismatch, with a plain retry loop as the control.
- **Privacy:** there is no sign-in. Anyone who has a basket's id can read it.
- **Limits:** a restart forgets everything, and at most 500 baskets are kept. A belief is 8 to 400 characters.
- **Not included:** a real broker, fees, market hours and a stored journal.
