# File each tax return once

A billing platform sends a webhook when a month closes, and a sales tax return has to be filed. This demo breaks that path on purpose and counts how many returns the tax authority received. The answer should always be one.

**Live demo:** https://billing-webhook-filing-once.demo.tanglement.ai (all data is made up, the tax authority is simulated)

![The demo after a failed filing is fixed](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Replay the webhook**: three deliveries, one return.
2. Untick **Protections on**. The same three deliveries now file three returns. Tick it again.
3. Press **Reply gets lost** and **Worker crashes mid-filing**. The retry gets the original receipt back instead of filing again.
4. Press **Amount changes after filing**. No second return; the filing is flagged for an amendment.
5. Press **Bad tax id**, then **Try a blind retry instead** (refused), then **Ask the model** and **Approve**.
6. Press **Call the MCP server** to see the same data the way an AI tool would.

## How it stays at one

| Risk | What stops it |
|---|---|
| The same event arrives again | The event id is recorded in the same transaction that queues the filing |
| The same month arrives as a new event | One filing per merchant, state and period |
| A retry after a timeout or crash | The authority gets the same idempotency key and returns the first receipt |
| The authority is down | Retries with growing delays, then a dead-letter list |
| A forged webhook | HMAC signature check |
| A model suggests the wrong fix | Code checks the action, a person approves it, and the tax id comes from the merchant record |

## Run it

Needs Node 22.18 or later.

```bash
cd projects/billing-webhook-filing-once
npm install
npm start        # http://localhost:8080
npm test
npm run eval     # every failure, protections on and off
```

## Technical details

**Stack:** TypeScript on Node 22 (no web framework), PostgreSQL via [PGlite](https://pglite.dev/) running in the process, Docker.

- `src/engine.ts`: webhook intake, the job queue (claim with a lease and `FOR UPDATE SKIP LOCKED`, exponential backoff, dead letter after 5 attempts) and the simulated authority.
- `src/scenarios.ts`: the eight failures. `src/evaluate.ts` runs each with protections on and off.
- `src/triage.ts`: asks a model for one of three actions, falls back to keyword rules, and the page says which one answered. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint.
- `src/mcp.ts`: MCP over HTTP (JSON-RPC) with two read-only tools, `list_filings` and `get_filing`.

Endpoints: `POST /webhooks/billing` (header `x-signature`: hex HMAC-SHA256 of the body, with the published demo secret in `src/engine.ts`), `GET /v1/filings`, `POST /mcp`, `GET /health`.

Delivery is at least once; the single filing comes from the unique constraints and the idempotency key, which a real authority or filing partner has to support. Where it does not, a worker would have to look the return up before sending it again.

Limits: the database is in memory and holds one visitor's scenario at a time, time is simulated so retries run instantly, and there is one worker, so lease contention between parallel workers is not exercised. There is no Redis here: the queue is a Postgres table, which keeps the intake and the job in one transaction.
