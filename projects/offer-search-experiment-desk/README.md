# Should the new shopping search ship?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://offer-search-experiment-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A shopping team earns money when a shopper finds an offer, clicks through to the store and
buys. This demo tries a new way of ranking offers, follows a click to a credited order, and
says whether the new ranking should ship.

**Live demo: [offer-search-experiment-desk.demo.tanglement.ai](https://offer-search-experiment-desk.demo.tanglement.ai)**

The offers, stores, shoppers, search history and results are invented.

![The shopper screen beside the ship decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offer-search-experiment-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. In **Search offers** type thermos and press **A: keyword only**. No offers match.
2. Press **B: hybrid + personal**. The insulated travel mug appears, although thermos is not in its title or description.
3. Press **Go to store**, then **Complete purchase**. The order is credited to your click and you see the cashback.
4. Under **Affiliate attribution**, press **Send same order again**, then **Send an order 9 days late**. They show as duplicate and expired.
5. Press "Send 1000 shoppers per arm" four times. The answer says to keep running until 4000 per arm are in, then says Ship B.

## What it does

| Part | What it does |
|---|---|
| Shopper app | Search as one of three shoppers, in ranking A or B, and go to a store |
| Should version B ship? | Compares click and order rates of A and B, and ranking scores on graded searches |
| Affiliate attribution | Shows store reports and whether each was credited |

## Why it is built this way

- **B mixes two signals.** It adds a keyword score (BM25) to a meaning score built from offer text and from what shoppers bought after a search. The meaning score is a small word table, not a trained model.
- **History only lifts offers that already match.** In ranking B, a shopper's past category adds to the score of a matching offer. It can still change which six are shown.
- **No ship call before the planned sample.** Once shoppers are in, and unless search is too slow, below 4000 per arm the answer is to keep running. After that you can add more, and each look is tested again with no correction for repeat looks.
- **Order numbers are remembered.** The server keeps the numbers it credited until the click list starts over, and does not credit them again. An order more than 7 days after its click is not credited.

![Affiliate attribution with a credited, a duplicate and an expired order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/offer-search-experiment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> Q[Search A and B]
  S --> X[Simulated shoppers and test]
  S --> L[(Click and order ledger in memory)]
  X --> Q
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, a Node HTTP server |
| Page | React 18, built with Vite; the shopper screen uses React Native components drawn by react-native-web |
| Search and statistics | TypeScript modules |
| Tests | Vitest |

## Run it

Needs Node. The container image uses Node 22.

```bash
cd projects/offer-search-experiment-desk
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Decision rule:** with shoppers in, stop B if the 95th percentile search time is over a second. At the planned size, stop B if clicks fell by more than chance, and ship B if clicks rose by more than chance and the order rate did not fall. Otherwise keep running.
- **Test:** a two-proportion z test at 0.05.
- **Simulated shoppers:** they click by 16 graded searches, not by the ranker's scores. Those searches were written together with the sample search history, so B's gain shows how the method works and says nothing about real traffic.
- **Sample size:** the simulation stops at 12000 shoppers per arm.
- **State:** in memory, shared by all visitors, lost on restart or **Reset sample data**. The click list starts over after 200 clicks, and the ledger takes 400 store reports.
- **Tests:** search, personal history, attribution rules, the ship decision and the API.
- **Not included:** a native phone build, a search engine server, a trained model, a database and sign-in.
