# Money path merge gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://money-path-merge-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-runtime-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A trading app holds people's money, and coding agents now write many of its changes. This demo
is for the person who decides what ships. It replays one trading hour with and without a change,
and shows what money would move.

**Live demo: [money-path-merge-gate-demo.tanglement.dev](https://money-path-merge-gate-demo.tanglement.dev)**

All markets, traders, orders and changes are invented.

![A change blocked because it liquidates healthy positions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-path-merge-gate/docs/main.webp)

## Try it

1. On **Merge gate**, press **Replay all changes**. Each of the seven changes gets a verdict, and four counts appear.
2. Pick `Liquidate on last trade price so liquidations react faster`. The table shows positions closed while they were healthy at the mark price.
3. Open **Order ticket** and choose `Stock perp, market closed` under **Market**. You see that the book trades away from the oracle, where liquidation sits and what funding costs a day.
4. Open **Kill switches** and press the button beside **Order matching**. Go back to **Order ticket** and press **Place order**. The server rejects it.

## Screens

| Screen | What it does |
|---|---|
| Merge gate | Changes waiting to ship, each with its diff, risk tier, replay table and verdict |
| Order ticket | Fill price, slippage, liquidation price, loss on a 10% move, fee and funding, before you press |

The third tab, Kill switches, has a stop for order intake, matching, liquidation, funding and fees. The stops act on the order ticket, not on the merge gate.

## Why it is built this way

- **The replay runs the changed code.** Six of the seven sample changes swap a real function or setting in the engine, then both versions process the same orders and prices. The chart colour change swaps nothing. The table is computed on each run. The diff shown beside it is a short hand-written summary, and the replay covers one scripted hour, so a fault that hour does not trigger passes.
- **Money rules block a change on their own.** A healthy position closed, an order at the same price filled out of turn or an order traded twice stops the merge, even if the author calls it intended. These are the three rules the gate has. Harm that no row of the replay table counts is missed.
- **An unannounced difference in the table is blocked.** A change that moves fees or funding without saying so does not merge. A change that says so goes to two people. The "says so" flag is set on each sample change here, not read from a pull request.
- **The risk tier comes from the paths touched.** Matching, liquidation and order intake are tier 1, funding and fees tier 2, and the rest tier 3, which can merge without a reviewer if the replay matches. The list of touched paths is declared per change, not detected from code.

![The order ticket for a stock perp while the stock market is closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-path-merge-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] --> S[Node HTTP server]
  S --> G[Merge gate]
  S --> T[Order ticket and kill switches]
  G --> R[Replay: main engine and changed engine]
  R --> E[Order book, margin, funding, order intake]
  T --> E
  H[Seeded trading hour] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Screens | TypeScript, React 19, built with Vite |
| Server | Node.js built-in HTTP server |
| Engine | TypeScript: price-time order book, isolated margin, median mark price, capped funding, nonce and expiry checks |
| Tests | Vitest for the engine, the verdicts and the HTTP routes |

## Run it

Needs Node 22.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/money-path-merge-gate
npm ci
npm test
npm run build
npm start          # http://localhost:8080
```

## Technical details

- **Models.** No model is called. The changes marked as written by agents are sample data.
- **Replay.** A seeded generator builds 96 resting orders, 60 market orders, 200 positions, 60 price ticks with a three-tick wick on the last trade, and signed orders with some sent twice.
- **Mark price.** The median of the oracle, the book midpoint and the last trade.
- **Signed orders.** The intake checks chain id, expiry and nonce. It does not verify a signature, and no wallet or chain is connected.
- **Kill switches.** Held in server memory for each browser tab, so one visitor does not stop another. A restart turns them on again.
- **Not included.** Auto-deleveraging, cross margin, partial liquidation, tokenized share custody, live market data and a real repository hook.
- **Privacy.** No sign-in and no stored personal data. Request bodies are limited to 4,096 characters.
