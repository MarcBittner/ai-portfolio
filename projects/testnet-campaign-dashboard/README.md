# A points campaign that survives a chain reorg

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://testnet-campaign-dashboard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)
![React 19](https://img.shields.io/badge/React_19-149ECA)
![viem](https://img.shields.io/badge/viem-1E1E20)

A team running a test network wants people to try staking and lending, and then to pay out
points it can defend. This demo guides a visitor through the steps and counts points only
from what the test chain recorded.

**Live demo: [testnet-campaign-dashboard.demo.tanglement.ai](https://testnet-campaign-dashboard.demo.tanglement.ai)**

The wallets, assets and money are invented. The chain is a local test chain with no value.

![Onboarding steps beside the campaign funnel and leaderboard](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/testnet-campaign-dashboard/docs/main.webp)

## Try it

1. Press **Create test wallet and sign in**. You see zero points and a rank. No wallet extension is needed.
2. Press **Claim $10,000 test funds**, then **Swap $4,000 into tTBILL**, then **Lend 3,000 tTBILL**. Each is a transaction on the test chain, and your points and rank move.
3. Press **Borrow $1,000**, then **Loop x2**, then **Borrow $1,000** again. The last one is refused because it would pass 70% loan-to-value.
4. Press **Reorg the last block**. The chain replaces its newest block, so your loop and its bonus disappear. If another visitor acted after you, theirs goes instead.
5. Press **Stall the indexer**. An IndexerLag alert appears in the status bar. Press **Resume indexer** to catch up.

## What it does

| Part | What it does |
|---|---|
| Your onboarding | Sign-in and the test actions, with points and rank |
| Campaign dashboard | Where wallets drop off, traded volumes and a leaderboard |
| Break the indexer | Stall, resume and reorg buttons, a metrics link and past alerts |

The chain is shared, so sample wallets and other visitors are on the board too. A visitor's reorg can also make your next action fail.

## Why it is built this way

- **Points are computed from contract events.** Totals are not stored. When the indexer drops events after a reorg, the next dashboard read is already right. Each action has a cap, which does not stop one person from using many wallets.
- **The indexer compares block hashes.** A changed hash shows a reorg even at the same height. The chain keeps limited history, so a very deep reorg is outside what was tried.
- **The browser reaches the chain through a filter.** It passes a list of read methods and signed, value-free calls to the campaign contract. Other methods are refused.
- **Sign-in is a signed one-time message.** It sends no transaction, and the server deletes the nonce on the first signed attempt. The stall and reorg buttons need no sign-in at all.

![The indexer lag alert and the reorg counter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/testnet-campaign-dashboard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[React page] --> API[Express server]
  Page --> Filter[RPC filter]
  Filter --> Chain[Anvil test chain]
  Chain --> Contract[Campaign contract]
  Chain --> Indexer[Indexer]
  Indexer --> DB[(PostgreSQL)]
  API --> DB
  Indexer --> Monitor[Lag monitor]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript and Solidity |
| Server | Express on Node 22 |
| Page | React, built with Vite, signing through viem |
| Data | PostgreSQL |
| Chain | Anvil |

## Run it

Needs Node 22, `anvil` on your PATH (version 1.3.6 was used) and a PostgreSQL database you can throw away: the app drops and recreates its tables on start.

```bash
export DATABASE_URL=postgresql://localhost/campaign
npm ci
npm run typecheck
npm test
npm run build
npm start
```

Open http://localhost:8080. Set `PORT` to change the port. The `Dockerfile` puts the chain and the database in one image.

## Technical details

- **Wallet.** A throwaway key is made in the browser and kept in local storage.
- **Alerts.** The lag alert fires when the indexer is more than 2 blocks behind. A stall adds five new claims and ends by itself after 90 seconds.
- **Metrics.** `/metrics` shows block height, lag, reorgs, rolled back events and firing alerts in Prometheus text.
- **Tests.** They run the contract and indexer on a real test chain and database, covering repeat indexing, reorgs, the lag alert, the borrow limit, sign-in and the filter.
- **Not included.** A public test network, browser wallet extensions, protection against many wallets and alerts to a pager.
