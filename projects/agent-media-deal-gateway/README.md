# agent-media-deal-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small backend where ad inventory can be bought by a person or by an AI agent, and a booking is safe either way. The same transaction core sits behind a versioned REST API (v1 and v2), an MCP server and an A2A endpoint, with scoped keys, rate limits and a live event stream. Written in TypeScript on Node with no runtime dependencies.

**Live:** https://agent-media-deal-gateway.demo.tanglement.ai. Every publisher, placement, price and key is synthetic.

## Try it in three minutes

1. **See the inventory.** Press *GET /v2/placements*, then the v1 button: same data, older shape, with `Deprecation`, `Sunset` and `Api-Version` headers telling a client to move.
2. **Book a deal, then book it again.** The second identical request returns the first deal (`Idempotent-Replay: true`) and books nothing. The same key with a different quantity is refused with 422. A bid below the floor is refused with 409.
3. **Act as an agent over MCP.** List the tools, search under a price cap, book. Then try the read-only key: search works, booking is refused.
4. **Negotiate over A2A.** Read the agent card, bid at the floor (accepted), 7% under (counter-offer), 50% under (rejected), then book the counter-offer.
5. **Burst it.** 5,000 booking requests through the same path in one Node thread; the result shows deals per second and that inventory never went negative. The event stream beside it shows each booking as it happens and resumes from the last id if the connection drops.

## Why it is built this way

- One core, three doors. REST, MCP and A2A call the same `createDeal`, so a retry by a person and a retry by an agent hit the same idempotency ledger and cannot book twice.
- Agents are first-class callers: each key has an identity, a kind (human or agent) and scopes. A read-only agent can look but not book.
- Versions are explicit. v1 keeps working and says it is deprecated; v2 uses money objects in micros instead of floats.
- Money is integer micros. Inventory is decremented in the same step that checks it, so concurrent requests cannot oversell.
- Failure is part of the contract: 401, 403, 409, 422 and 429 (with `Retry-After`) each have a stable error code.

## Run it

```bash
cd projects/agent-media-deal-gateway
npm ci && npm test && npm start   # PORT defaults to 8080
```

## Technical details

- `src/core.ts`: inventory, idempotency ledger (fingerprint of the request per principal and key), token-bucket rate limiter, event ring buffer with sequence numbers, negotiation and burst runner.
- `src/app.ts`: REST routing for v1 and v2, MCP JSON-RPC (`initialize`, `tools/list`, `tools/call`) and A2A JSON-RPC (`message/send`, `tasks/get`, agent card at `/.well-known/agent.json`).
- `src/server.ts`: `node:http` server, SSE at `/v2/events` honouring `Last-Event-ID`, `/health`, static page.
- State is in memory and resets on restart or with *Reset demo data*; a production system would put the ledger and inventory in PostgreSQL and fan events out through a broker.
- The burst runs in-process, so it measures the core, not network throughput.
- Tests (`node --test`): idempotent replay, key reuse refusal, no oversell under a burst, floor and scope checks, rate limit and recovery, v1/v2 shapes, shared ledger across MCP and A2A, event resume.
