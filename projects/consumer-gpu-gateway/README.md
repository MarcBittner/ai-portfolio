# consumer-gpu-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://consumer-gpu-gateway-demo.tanglement.dev

![gateway console with fleet and billing](docs/screenshot.png)

A company sells AI model access, but the graphics cards doing the work sit in people's homes. Any of them can be unplugged, lose power halfway through an answer, or be busy with a game. This demo is the gateway in front of them: callers see one reliable API, weak machines are removed, and customers pay only for what reached them. All machines, customers and prices are invented.

## Try it

1. Press **Reset fleet**, then **Stream reply**. The reply arrives word by word and the line below says **Served by attic-4090 on attempt 1**.
2. In the Fleet table set **attic-4090** to **unplugs it**, then press **Stream reply** again. The reply still arrives, now **on attempt 2** from another node.
3. Set **den-3090** to **power cut mid-reply**, then press **Send 40 requests**. A few are cut off. The event list shows each cut and that only the delivered tokens are billed.
4. Press **Run fleet tick**. Failing nodes show **evicted** and standby nodes are added so five keep serving.
5. Press **Queue batch of 60**. The counter climbs to 60 done, and the billing ledger shows those rows as **batch**, at half price.

## Why it is built this way

- A request moves to another node only before its first token. After that a retry would repeat text the caller already has, so the stream ends and the bill stops at the last token delivered.
- The gateway reserves KV cache (the model's working memory) for each request before sending it. When every node is full the caller gets 429 with `Retry-After`, and batch work waits.
- Routing and eviction use what the gateway observes (failures, measured speed), never the fault setting. Small timing jitter is ignored so healthy nodes keep a stable order.
- Each request writes one OpenTelemetry span, and the billing ledger is read back from those spans. The trace and the invoice cannot disagree.

## Technical details

- Rust with Pingora as the proxy and Tokio for background work. OpenAI-style `POST /v1/chat/completions` (streaming) and `/v1/embeddings`, with `x-customer` and `x-priority: batch` headers.
- `src/gateway.rs` routes, retries and meters. `src/fleet.rs` scores, evicts and autoscales, with no I/O. `src/meter.rs` records spans and prices them.
- The nodes are small HTTP servers in the same process, each on its own local port. They do not run a model; they stream fixed text at each card's rated speed. One word counts as one token.
- Tests: unit tests for routing, eviction and pricing, and tests that start the gateway and break nodes under it. Both run in CI.
- State is in memory, shared by all visitors, and clears on restart.
- Not included: WireGuard tunnels to nodes, real inference engines, span export to a collector, API keys, more than one gateway server, model benchmarking.

```sh
docker build -t consumer-gpu-gateway . && docker run -p 8080:8080 consumer-gpu-gateway
```
