# On-chain order book with batch auctions

A Go matching engine that behaves like a blockchain exchange module. Orders wait in a mempool. A block executes them in order, then clears the book once, at a single price for everyone. Every block is hashed, so a second node can replay the log and must get the same hashes. A REST API, a WebSocket stream and a typed Go client sit on top.

**Live demo:** https://onchain-orderbook-batch-matcher.demo.tanglement.ai · Synthetic market, fictional accounts. No chain is contacted and no funds exist.

## Try it (about three minutes)

1. Press **Queue 4 crossing orders and produce a block**. Two buys and two sells cross. Every trade prints the same price, and that price does not change if the orders arrive in another order.
2. Press **Send a sell you cannot afford**. That one transaction fails with a reason and the block still lands.
3. Press **Replay the log**. A fresh engine re-executes every block and every hash matches.
4. Press **Edit one old order, then replay**. One quantity in an old block changes by one unit. The replay names the first block where the hash diverges, which is the block that was edited.
5. Press **Benchmark 20,000 orders**. Blocks of 500 orders, orders per second, block p50 and p99, then a replay and an invariant check on the whole run.

## Why it is built this way

- **Frequent batch auction.** Matching order by order rewards whoever is first by a microsecond. Clearing a block at one price removes that edge. The price maximises matched volume; ties go to the smallest imbalance, then the price nearest the last trade, then the lowest price. Inside the clearing price, earlier orders fill first.
- **Deterministic by construction.** Integer prices and quantities, no floats, no map iteration in any decision, state hashed with a fixed encoding. A node that disagrees is found by the first differing block hash.
- **Failed transactions are results, not crashes.** Funds are checked when a transaction executes, so a block can hold a rejected order and still be valid.
- **Invariants are checked after every produced block:** total supply unchanged, locked funds equal what the resting orders need, nothing over-committed, the book never crossed.
- **The stream never blocks the chain.** A WebSocket subscriber with a full queue misses a message instead of slowing block production.

## API

| Call | What it does |
|---|---|
| `POST /v1/orders` | queue a limit order (`trader`, `side`, `price`, `qty`) |
| `DELETE /v1/orders/{id}?trader=` | queue a cancel |
| `GET /v1/orderbook` | levels, last price, height |
| `POST /v1/blocks`, `GET /v1/blocks/{height}` | execute the mempool as a block, read a block |
| `POST /v1/verify[?tamper=1]` | replay the log on a fresh engine |
| `POST /v1/bench?orders=N` | private benchmark, capped at 50,000 |
| `GET /v1/stream` | WebSocket: a snapshot on connect, then one message per block |

The Go client is in `client/` (`Place`, `Cancel`, `Book`, `ProduceBlock`, `Block`), tested against the real handler.

## Why this fits a Go exchange-protocol role

The role is Go on a decentralised order book: matcher, trade execution, REST and WebSocket APIs, a Go client. This demo is those pieces in miniature, with the property that matters on a chain, deterministic execution that another node can verify. It does not use the Cosmos SDK, Geth or Solidity; the module boundary (transactions in, a block result and a state hash out) is the same shape.

## Technical details

- Go 1.22, standard library only. `internal/engine` (matching, settlement, invariants, replay), `internal/api` (HTTP and a small RFC 6455 server), `client/`, `cmd/orderbook` (embedded single-page UI).
- Tests: `go test -race ./...` covers uniform clearing price, arrival-order independence, time priority, failed transactions, cancel and release of funds, 200 random blocks with invariants and replay, tamper detection, the HTTP flow, the benchmark, the WebSocket stream and the client.
- Single process, in-memory state, one market, limit orders only. The log keeps the last 2,000 blocks.
