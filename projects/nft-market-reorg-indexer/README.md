# A marketplace indexer that survives a rewritten blockchain

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nft-market-reorg-indexer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A blockchain can rewrite its newest blocks. A payment or a sale that a marketplace already
saw can then vanish, and a shop may have shipped goods it was never paid for. This app
follows a marketplace's events, takes back what the chain took back, and waits before shipping.

**Live demo: [nft-market-reorg-indexer.demo.tanglement.ai](https://nft-market-reorg-indexer.demo.tanglement.ai)**

The chain, the NFTs, the wallets and the orders are invented and simulated.

![Orders, chain controls and NFT listings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nft-market-reorg-indexer/docs/main.webp)

## Try it

Visitors share the data, so press **Reset demo** first.

1. On the Glass Tiger poster order, press **Pay**, then **Ship**. Shipping is refused: the payment is too new.
2. Soon after, press **Reorganise the chain**. The order goes back to awaiting payment and the list under the controls shows the rollback.
3. Press **Pay** again, then **Mine 10 blocks**, then **Ship**. The order shows shipped.
4. Press **Deliver old events again**, then **Check database against chain**. The repeats are ignored and the check reports 0 differences.
5. Under **NFT listings**, press **Buy** on an NFT, then **Reorganise the chain** right away. The listing comes back.

## What it does

| Part | What it does |
|---|---|
| Orders | Pay on the chain, ship off the chain, with a count of confirmations |
| Chain and indexer controls | Rewrite the chain, pause and resume the indexer, replay events, check the data |
| NFT listings | Search, filter and sort what is for sale, buy, and read an NFT's chain history |

## Why it is built this way

- **A repeated event is counted once.** Each block and its events are saved in one database transaction, and an event is keyed by its transaction hash and log position. This rests on that pair being unique.
- **A rewritten block is spotted by its hash.** The indexer drops what came after the last matching block and rebuilds the tokens and orders those blocks touched. An order already marked shipped stays shipped.
- **Shipping waits for 10 confirmations.** The server syncs, then refuses a payment that is not that deep, and refuses while the indexer is paused. The demo's reorg button does not reach a payment that deep; a real chain could.
- **Cached listings go stale together.** The cache key carries a number that rises when new blocks or a rollback are indexed. Entries also expire after 30 seconds. Only the listing search is cached.

![The indexer paused, with the warning that it is behind the chain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nft-market-reorg-indexer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Express app]
  M[Simulated market] --> C[In-memory chain]
  A --> M
  C --> I[Indexer]
  I --> P[(PostgreSQL)]
  I --> R[(Redis)]
  A --> P
  A --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, Express |
| Data | PostgreSQL 15 with `pg`, Redis |
| Chain | A simulated chain that writes logs encoded with `ethers` |
| Page | Static HTML and JavaScript |
| Tests | Vitest over HTTP |

## Run it

Needs Node 22, PostgreSQL and Redis. Use an empty database: the app drops and recreates its tables when it starts, and so do the tests.

```bash
cd projects/nft-market-reorg-indexer
export DATABASE_URL=postgresql://localhost/indexer_demo   # your empty database
export REDIS_URL=redis://127.0.0.1:6379
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Data:** NFTs, listings and two starting orders are seeded. A new block arrives every 5 seconds for 5 minutes after a start or after the page was last used. A restart, **Reset demo** or a chain past 3000 blocks starts again.
- **Replay:** **Deliver old events again** sends the events of up to the last 50 blocks.
- **The check:** compares owners, listing states, stakes and payments with the chain's own logs. It does not compare bids or prices.
- **Health:** `GET /health` answers `degraded` when the indexer is more than 5 blocks behind.
- **API:** `GET /api/listings`, `/api/nfts/:id`, `/api/orders`, `/api/status` and `/api/audit`, plus the actions behind the buttons.
- **Tests:** the confirmation rule, a dropped payment, a dropped sale, repeats, catching up, search and caching, and the check.
- **Not included:** a connection to a real chain node, fetching NFT metadata, sign-in, wallets and database migrations.
