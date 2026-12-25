# An order book that trades each block at one price

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://onchain-orderbook-batch-matcher.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Matching orders one by one rewards whoever arrives first. This app collects orders into blocks, and the trades in a block share one price. It also lets anyone run the history again and check that the result is the same, as a blockchain node would.

**Live demo: [onchain-orderbook-batch-matcher.demo.tanglement.ai](https://onchain-orderbook-batch-matcher.demo.tanglement.ai)**

The market and accounts are invented. No blockchain is contacted and no money exists. Visitors share one order book.

![The order book, recent blocks and account balances](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onchain-orderbook-batch-matcher/docs/main.webp)

## Try it

These steps assume a freshly reset market that no one else is changing, so press **Reset** first.

1. Press **Queue 4 crossing orders and produce a block**. The trades it lists carry the same price.
2. Press **Send a sell you cannot afford**. That order fails with a reason and the block is still produced.
3. Press **Replay the log**. A fresh engine runs the blocks again. It reports that the hashes match.
4. Press **Edit one old order, then replay**. One quantity in a past block changes by one unit and the replay names that block as the first mismatch.
5. Press **Benchmark 20,000 orders**. When no other benchmark is running, it shows orders per second and block times on a separate engine.

## What it does

| Part | What it does |
|---|---|
| Order book | Shows buy and sell levels, updated over a WebSocket |
| Submit an order | Queues an order, produces a block or resets the market |
| Recent blocks | Lists the latest blocks with trades, price and hash |
| Accounts | Shows each account's balances and locked funds |

## Why it is built this way

- **Trades in a block share one price.** Among the order prices, the one with the most matched volume wins, then the smallest imbalance, then the nearest to the last trade, then the lowest. The limit: time still decides which orders at the same price fill first, and huge quantities can overflow the sums.
- **The same log gives the same hashes.** Prices and quantities are whole numbers, and orders are sorted before matching. Each block's hash covers the previous hash, its orders, its trades and the balances. The limit: resting orders are not hashed directly.
- **A failed order does not fail the block.** Funds are checked when the order runs, and the block records the reason. The limit: some very large price times quantity values overflow the check and get through.
- **A slow listener does not hold up the chain.** A WebSocket subscriber with a full queue misses a message. The limit: that message is not sent again.

![The replay naming the block that was edited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/onchain-orderbook-batch-matcher/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|REST| A[api: queue and blocks]
  K[Go client] -->|REST| A
  A --> E[engine: match and settle]
  A --> L[(Block log in memory)]
  A -->|WebSocket| B
```

## Stack

| Layer | Choice |
|---|---|
| Engine and server | Go 1.22, standard library only, with its own small WebSocket code |
| Page | One HTML file built into the program with `embed` |
| Client | A typed Go package in `client/` |
| Tests | Go tests for pricing, funds, cancels, replay, the API, the stream and the client |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/orderbook   # then open http://localhost:8080
```

`PORT` changes the port.

## Technical details

- **Main API calls:** `POST /v1/orders`, `DELETE /v1/orders/{id}?trader=`, `GET /v1/orderbook`, `POST /v1/blocks`, `GET /v1/blocks/{height}`, `POST /v1/verify`, `POST /v1/bench?orders=N` up to 50,000 and `GET /v1/stream`.
- **Client:** it can place and cancel orders, read the book, produce a block and read one.
- **Checks after a block:** total supply, locked funds against resting orders, no overdrawn account and a book that is not crossed. The result is returned with the block.
- **Limits:** one market, limit orders, state in memory. The log keeps 2,000 blocks, and after it is trimmed a replay is refused until a reset.
- **Not included:** sign-in, so a caller can trade, cancel or reset as anyone. No signatures and no network of nodes.
