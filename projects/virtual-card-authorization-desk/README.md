# Virtual card authorization: charge right, once

A virtual card is asked to pay. The answer has about a quarter of a second, and it must not charge twice, pass the card's limit, or decline a good purchase. This demo breaks that path on purpose and shows what the cardholder ends up paying.

**Live demo:** https://virtual-card-authorization-desk.demo.tanglement.ai (all cards, merchants and traffic are made up)

![The demo after a rule change is blocked](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Network retries the charge**: three identical requests, one charge.
2. Untick **Protections on**. The same cardholder now pays three times, and the service targets below turn red. Tick it again.
3. Press **Two charges at the same instant**: only one fits under the monthly limit.
4. Press **Stolen card number**, then **Explain this decline to the cardholder**.
5. Under **Before a rule change ships**, press **Tighten merchant lock**. It sounds safer and is blocked, because it would decline most good charges.

## What it shows

| Risk | What stops it |
|---|---|
| The network sends a charge again | The request id is recorded with its decision; a repeat gets the first answer |
| A request id is reused for a different charge | Refused, and nothing is charged |
| Two charges race past a limit | One decision at a time per card |
| A slow dependency makes a good charge time out | A deadline: small charges are decided on the card's own rules, large ones are declined |
| A rule change declines good customers | The change is replayed against traffic before it ships |
| A model tells the cardholder something untrue | Code checks the draft for invented amounts; if it fails, a plain template is sent |

The model never decides a charge. It only words the message, and the page says whether the model or the code wrote it.

## Run it

Needs Node 22.18 or later.

```bash
cd projects/virtual-card-authorization-desk
npm install
npm start        # http://localhost:8080
npm test
npm run eval     # every failure, protections on and off
```

## Technical details

**Stack:** TypeScript on Node 22 (no web framework, no runtime dependencies), Docker.

- `src/engine.ts`: card rules, idempotency, per-card ordering, the 250 ms deadline and stand-in approval.
- `src/scenarios.ts`: the six failures. `src/evaluate.ts` runs each with protections on and off.
- `src/traffic.ts`: 1,000 seeded authorizations, the service targets, and the release check (limit: 0.5% of good charges newly declined, no blocked charge newly approved).
- `src/explain.ts`: asks a model for two sentences and validates them. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint.

```bash
curl -X POST https://virtual-card-authorization-desk.demo.tanglement.ai/v1/authorizations \
  -H 'idempotency-key: demo-1' -d '{"card":"shopping","merchant":"Cartly","amountCents":2500}'
```

Limits: state is in memory in one process, and answer times are simulated, so they show the effect of the deadline rather than measure a server. With several instances on a document database, the per-card ordering would become a unique index on the request id and a conditional update on the card (`spent + amount <= limit`), written in one transaction.
