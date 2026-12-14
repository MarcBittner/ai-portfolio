# maas-token-gateway-lab

A gateway for a paid model-as-a-service: it accepts OpenAI-style and Anthropic-style requests, streams the answer, chooses which model server should serve each request, survives a server failing, keeps tenants apart, and counts every token exactly once so the invoice matches the ledger.

Live: https://maas-token-gateway-lab.demo.tanglement.ai

The model servers behind it are simulated and the page says so. The gateway logic is real Go, with tests. No model is called and no one's data is used; the demo keys are public and synthetic.

## Try it (about three minutes)

1. **Stream a chat.** Press Send. Tokens arrive one by one. Below the answer is the routing table: every server that could serve the model, its score and why, and which one was chosen. Switch to the Anthropic format and send again: same gateway, different wire format.
2. **Break two regions.** Take the chat-s servers in us-west and us-east down and send four requests. The first requests fail over before any token is sent. After three failures the circuit breaker opens on each broken server and the router stops trying it.
3. **Prefix cache.** Send the same system prompt twice. The second request goes to the server that already holds that prefix, bills the cached part at the cached price, and starts faster.
4. **Burst.** Send 40 requests at once. The router spreads them over the pools; what does not fit is shed with a 503 instead of waiting forever.
5. **Metering exactly once.** Send five requests, turn on duplicate delivery, replay the last ten events, and press Reconcile: the ledger still equals an invoice recomputed from the request records. Switch the idempotency check off, replay again, and reconcile shows the mismatch a billing defect would cause.
6. **Tenant safety.** No key is refused. One tenant's key cannot read another tenant's usage. A forged tenant header changes nothing. A small prepaid balance stops spending. A burst limit returns 429.

## Why it is built this way

- Identity comes only from the API key, and everything else fails closed.
- Cost is integer nano-dollars per token class (uncached input, cached input, output, reasoning), so there is no rounding to argue about.
- The ledger is fed through a queue that may deliver an event twice. Idempotency on the request id is what makes the total right, and a test proves the reverse: with it off, reconcile fails.
- A request that produced no token is never billed; a client that disconnects mid-stream is billed for what was generated.
- Traces and request records keep token counts, never prompt or completion text. A test checks this.
- The prepaid cap reads the asynchronous ledger, so it can overshoot by what is in flight. That bound is stated, not hidden.

## What it does not do

Real model servers, real GPUs, KV-cache tiering, multi-region control-plane replication and a real billing system are out of scope. Failover happens before the first token only; a stream that dies halfway is not resumed.

## Run it

    ./run.sh serve     # http://127.0.0.1:8080
    ./run.sh test      # go test -race ./...
    ./run.sh eval      # 15 end-to-end checks, exit 1 on any failure

## Technical details

| Piece | Where |
|---|---|
| Simulated model server: prefill by uncached tokens, token streaming, prefix cache, circuit breaker | `internal/gw/endpoint.go` |
| Ranking by load and prefix-cache hit; skipped servers with reasons | `internal/gw/router.go` |
| Admission (key, rate limit, prepaid cap), failover, metering, traces | `internal/gw/server.go` |
| OpenAI `/v1/chat/completions` and Anthropic `/v1/messages`, streaming and not | `internal/gw/server.go` |
| Usage ledger, queue with duplicate delivery, replay, reconcile | `internal/gw/meter.go` |
| Eval: fail-closed auth, SSE shape, exactly-once with a negative control, failover, breaker, shedding, prefix cache, isolation, cap, rate limit | `internal/gw/eval.go` |
| Page | `cmd/maasgw/web/index.html` |

Go 1.22, standard library only, one static binary in a distroless image.
