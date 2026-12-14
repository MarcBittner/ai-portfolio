# RPC node failover router

A small Go gateway in front of four blockchain RPC nodes. Break one node, send the same load through plain round robin and through health-aware routing, and see what callers would have got.

**Live demo:** https://rpc-node-failover-router.demo.tanglement.ai

![The demo after a node went stale](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens with one node 40 blocks behind. It still answers every request successfully, so round robin serves stale chain data and no error-rate alert fires. The health-aware router sees the lag and sends it nothing.
2. Click **slow tail**: p99 latency falls because a slow read is hedged to a second node.
3. Click **down** or **erroring**: round robin passes the failures to callers; the router retries elsewhere and opens a circuit breaker.
4. Press **eth_sendRawTransaction**: a write goes to exactly one node.
5. Press **Write the incident note**, then **Run the eval**.

## Why it is built this way

- A node that is behind is worse than a node that is down, because it looks fine. Block height is part of health.
- Reads can be sent twice. Writes cannot: a timed-out send may already be in the mempool.
- Code measures and decides. The model only rewords the note, and its text is thrown away if it contains a number, node name or event that code did not produce. The page says which one you are reading.

## Why this fits a low-latency Go platform role

A ranking or recommendation platform lives or dies on tail latency under concurrent load, and the gateway in front of its model-serving nodes is a core platform component. This one shows that work: per-node latency scoring, hedged reads with cancellation of the loser, a circuit breaker with single-trial half-open, writes that are never duplicated, and a 600-request, 24-way concurrent run that reports p99 for both policies. It is Go standard library only, tested with the race detector.

## What is simulated

The nodes are in-process fakes with injected faults, and the chain advances one block every 100 ms. There is no real blockchain behind it. The router, the goroutines, the timeouts and the measured latencies are real.

## Run it

```sh
go run ./cmd/rpcrouter          # http://localhost:8080
go test -race ./...
go run ./cmd/rpcrouter eval     # diagnosis scored per class
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to have a model word the note. Without it a template does.

## Technical details

- Go standard library only; one static binary.
- `internal/router`: node choice by recent latency (in 20 ms steps, ties rotate), block-lag exclusion from a 50 ms prober, a circuit breaker that opens after 3 consecutive failures and half-opens with a single trial request, hedged reads after 40 ms, at most 3 attempts per read, 300 ms deadline, context cancellation of the losing request.
- `internal/lab`: 600 requests at concurrency 24 per policy. The diagnosis sees only what each node did under round robin, not which fault was injected.
- The eval injects each fault into each node in turn. It is a regression gate on clearly separated synthetic faults, not a claim about accuracy on real node fleets.
- API: `POST /rpc?fault=down&node=us-east-a` (JSON-RPC with the route attached), `POST /api/run`, `POST /api/explain`, `GET /api/eval`, `GET /health`.
- Not covered: websocket subscriptions, per-method routing to archive nodes, response caching, chain reorganisations.
