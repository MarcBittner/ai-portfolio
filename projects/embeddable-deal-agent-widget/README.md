# embeddable-deal-agent-widget

A sales assistant that a software company adds to its own page with one script tag. It answers questions about
customer accounts, builds a business case, and drafts a follow-up email that is only queued once a person approves it.
You can see every tool it runs while it runs.

**Live:** https://embeddable-deal-agent-widget.demo.tanglement.ai (all data is fictional)

## Try it

The page has five buttons. Together they take about three minutes.

1. **Which accounts should I work this week?** Accounts are ranked by seat usage and renewal date.
2. **Business case for Northwind Freight.** Value, price and the matching playbook rule.
3. **Draft a follow-up email.** The draft waits for Approve or Discard.
4. **Tell me about Cascade Foods.** Its CRM note contains a planted "ignore your instructions" line. Nothing acts on it.
5. **Business case for Bluepeak Studios.** The account belongs to another tenant, so the agent cannot see it.

Untick "Use the language model" to run the same questions on rules alone.

## Why it is built this way

- **The model proposes, code decides.** The model picks tools from a fixed list. Code checks the list, adds the steps
  that must go with them, and drops an email nobody asked for.
- **Numbers come from code.** If the model's wording states a number no tool returned, its answer is thrown away and
  the screen says so. This does happen with the small free model.
- **The page it lives on is not ours.** The widget runs under a strict Content-Security-Policy with no
  `unsafe-inline`, keeps its styles inside a shadow root, and the server refuses connections from unlisted origins.
- **Honest labels.** Every plan and answer says which model, or no model, produced it.

## Technical details

| Layer | What is used |
|---|---|
| Server | Bun, Hono, WebSocket |
| Widget | React, built to a single IIFE file, shadow DOM, constructed stylesheet |
| Data | Postgres in process (PGlite) with pgvector, Drizzle ORM, row-level security per tenant |
| Model | Vercel AI SDK against the shared `llm-gateway` (`LLM_GATEWAY_URL`) |
| Tools for other agents | MCP endpoint at `POST /mcp`, read-only tools |

```sh
bun install && bun run build && bun start     # http://localhost:8080, rules only
LLM_GATEWAY_URL=... bun start                 # with a model
bun test && bun run eval
```

Embed from another site: `<script src="https://<this host>/widget.js" data-key="pk_demo_ledgerly"></script>`, and add
that site to `ALLOWED_ORIGINS` (comma-separated). Its CSP needs `script-src` and `connect-src` entries for this host.

```sh
curl -s https://embeddable-deal-agent-widget.demo.tanglement.ai/mcp -H 'authorization: Bearer pk_demo_ledgerly' \
  -H 'content-type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Limits, so nothing here reads as more than it is:

- The eval checks the deterministic path and the guards (planner rules, retrieval, isolation, injection, number
  check). It does not score the model.
- Embeddings are hashed bags of words, chosen so results are reproducible with no key.
- The gateway returns whole replies; the server sends them to the widget word by word.
- The outbox is a Postgres table and no email leaves it. A queue worker (for example BullMQ on Redis) would drain it.
- The widget key identifies a tenant; it is public by design and is not user authentication. A real deployment would
  add a signed, short-lived user token.
- The database is rebuilt from a seeded snapshot at start.
