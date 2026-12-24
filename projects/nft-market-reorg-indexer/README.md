# nft-market-reorg-indexer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://nft-market-reorg-indexer-demo.tanglement.dev

![marketplace indexer screen with orders and listings](docs/screenshot.png)

A blockchain can rewrite its last few blocks. When it does, a payment or an NFT sale that a marketplace already saw can disappear, and the shop may have shipped goods it was never paid for. This demo indexes a marketplace, undoes what the chain undid, and refuses to ship until a payment is 10 blocks deep. All data is invented and the chain is simulated.

## Try it

1. On order `#1 Printed Glass Tiger poster`, press **Pay**, then **Ship**. Shipping is refused because the payment has only a few confirmations.
2. Within 30 seconds, press **Reorganise the chain**. The order goes back to *awaiting payment* and the list under the controls shows the rollback.
3. Press **Pay** again, then **Mine 10 blocks**, then **Ship**. The order shows *shipped*.
4. Press **Deliver old events again**, then **Check database against chain**. Every repeat is ignored and the check reports 0 differences.
5. Under **NFT listings**, press **Buy** on any NFT, then **Reorganise the chain**. The listing comes back.

## Why it is built this way

- Each block and its events are written in one PostgreSQL transaction, keyed by transaction hash and log position. A repeated delivery changes nothing.
- A reorg is found by comparing stored block hashes with the chain. Only the NFTs and orders touched by the removed blocks are rebuilt, from the events that remain.
- Following new blocks and catching up after a pause are the same loop, so backfill has no separate code to go wrong.
- Redis keys carry an index version. A new block or a rollback retires every cached page at once, with no per-page invalidation to miss.

## Technical details

- Node.js 22, TypeScript, Express 5, PostgreSQL 15 with parameterised SQL, Redis, ethers 6 for ABI encoding and decoding of event logs.
- The chain is in memory: linked block hashes, real ABI-encoded logs and forks. The indexer reads it through a two-method interface (`head`, `block`).
- API: `GET /api/listings` (search, collection, maximum price, sort, limit, offset), `GET /api/nfts/:id` with history, `GET /api/orders`, `GET /api/status` (lag, reorg and duplicate counts), `GET /health` (reports `degraded` when more than 5 blocks behind).
- Tests: Vitest over HTTP against a real PostgreSQL and Redis. They cover the confirmation rule, a dropped payment, a dropped sale, repeated delivery, backfill, search and caching, and the consistency check.
- Visitors share one dataset. Blocks arrive every 5 seconds while someone is using it, and data resets on restart.
- Not included: a connection to a live BNB Smart Chain node, fetching metadata from IPFS or Arweave (only the addresses are stored), sign-in, wallets, schema migrations, outbound alerting.

```sh
docker build -t nft-market-reorg-indexer . && docker run -p 8080:8080 nft-market-reorg-indexer
```
