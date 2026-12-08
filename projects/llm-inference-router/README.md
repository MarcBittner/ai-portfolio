# llm-inference-router

A router that sits in front of several language-model providers and decides, request by request, which one should answer: the cheapest one that is good enough at this kind of task, with a fallback when it fails.

**Live demo:** https://llm-inference-router.demo.tanglement.ai

![llm-inference-router](docs/screenshot.png)

## Try it (about 3 minutes)

1. Open the live page. A sample alert is already loaded. Press **Send through router**. The result shows which provider answered, what it cost and how long it took.
2. Look at the **Decision log**. Press **Explain + replay** on the row: you see the full ranking of all five providers, why the winner won, and a check that re-running the decision from its saved inputs gives the same choice.
3. In **Break a provider**, break the provider that just answered, change "Optimize for" to a different goal, and send the same sample again. The log shows the first attempt failing and the router falling back to the next one.
4. Pick **Policy violation (card number)** and send. The request is blocked before any provider is called, and the rule that fired is shown.
5. Press **Replay 40 synthetic requests**. The savings panel compares what was spent with what it would have cost to send everything to the largest model, and shows response-cache hits and prefix-cache token savings. The benchmark table shows the quality numbers the router routes on.
6. In the MCP panel, call `get_routing_stats` or `explain_decision`: the same data is available to an agent over the Model Context Protocol.

## What is real and what is simulated

- Real: the routing logic, the policy checks, the caches, the decision log and replay, the savings arithmetic, the OpenAI-compatible endpoint and the MCP server.
- Simulated: the five providers. Their prices, speeds and benchmark scores are a synthetic profile table in `providers.py`; no vendor is called. The benchmark is a seeded pass/fail simulation over 8 labelled items per task type.
- Live model text: the answer text in the playground comes from the shared free LLM gateway. The page shows which tier wrote it (a free hosted model, a small model on CPU, or an offline text). That tier is not the provider the router picked, and the page says so.

## Why it is built this way

- Routing is a pure function of (task, token estimate, quality table, objective, open circuit breakers). The inputs are stored with every decision, so any decision can be replayed and must give the same answer.
- Quality comes from a benchmark table, not from a guess. Run the benchmark with another seed and the routing changes; old decisions still replay because they carry their own snapshot.
- Policy runs first and never reaches a provider. The caches and the circuit breaker only change cost and availability, never what is allowed.

## Run locally

```bash
cd projects/llm-inference-router
./run.sh setup
./run.sh serve     # http://127.0.0.1:8041
./run.sh test
./run.sh eval      # offline replay of 60 requests with pass/fail gates
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` to get live answer text. Without it the playground shows costs and routing only.

## Technical details

- **Stack:** Python 3.11, FastAPI, in-memory state (nothing persisted, resets on restart), one static HTML page. 256 MB container, listens on `$PORT`, `GET /health`.
- **Endpoints:** `POST /v1/chat/completions` (OpenAI shape, extra `objective` field, routing metadata in `x_router`), `GET /v1/models`, `POST /mcp`, `/api/*` for the page.
- **Providers:** five synthetic profiles across `cloud-a`, `cloud-b` and `edge`, each with price per million input and output tokens, base latency, tokens per second and a skill per task type (`classify`, `extract`, `summarize`, `codegen`, `reason`).
- **Ranking:** per objective (`balanced`, `cheapest`, `fastest`, `quality`) a quality floor removes weak providers; the rest are ordered by `quality - wc*cost/max_cost - wl*latency/max_latency`. If nobody clears the floor the best-quality provider is used. Ties break by provider id.
- **Execution:** eligible providers are tried in order; a failure is logged and the next is tried. After 2 consecutive failures a provider's circuit opens and it is excluded.
- **Caches:** an exact-match response cache (hit = $0) and a per-provider system-prompt prefix cache that bills cached input tokens at 10 percent.
- **Policy:** card number, US social security number, API key patterns, prompt-injection phrases, 4000 character limit.
- **Replay:** `engine.replay(id)` re-ranks from the stored snapshot and compares both the full ranking and the choice.
- **MCP:** JSON-RPC 2.0 over HTTP POST. Methods `initialize`, `tools/list`, `tools/call`, `ping`; tools `get_routing_stats`, `list_providers`, `explain_decision`, `route_preview`.
- **Tests:** `tests/` covers routing, policy, benchmark determinism, fallback and breaker, replay, savings arithmetic, the OpenAI contract and the MCP methods. `./run.sh eval` gates on savings of at least 40 percent against always-largest, replay of every decision, analytics equal to recorded costs, and the policy block.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
