# payment-requirements-to-graphql-spec

Paste a business requirement for a legal-payments product (client retainers held in a trust account) and get back: which trust-accounting rules the text actually states, a GraphQL schema generated from those rules, and end-to-end attack scenarios that show which dangerous behaviours the requirement leaves open.

**Live:** https://payment-requirements-to-graphql-spec.demo.tanglement.ai (synthetic requirements, no real accounts or money)

## Try this (about 3 minutes)

1. Open the page. Sample 1 is loaded. Press **Analyze**. All six rules are found, the schema appears, and all six attack scenarios say ENFORCED (for example "settle an invoice nobody approved" is rejected with `INVOICE_NOT_APPROVED`).
2. Press sample 2 ("silent on fees and refunds"), then Analyze. Three rules are found. Three attack scenarios say **GAP**: a $3,000 refund against $1,000 unearned succeeds, a negative trust balance is possible, a retried deposit posts twice. That list is what you take back to whoever wrote the requirement.
3. Untick a rule in the table. The schema and scenarios recompute at once, so you can see exactly which line of the requirement closes which attack.
4. Press sample 3 (same intent in plain words). The keyword baseline finds nothing. With the gateway switched on, a model proposes rules; they are shown as "model only" and are not enforced until you tick them.
5. Read the eval table at the bottom: per-rule precision and recall of the keyword baseline on 32 labelled sentences, and the regression gate.

The line above the rules says which model answered. On the free path it is a small model (Qwen2.5-3B on CPU), the first call can take around 20 seconds, and the page says so. If the gateway is unreachable, rate limited, or on its offline tier, the result is keyword rules plus a template summary, and the page says that instead.

## Why it is built this way

- **Code decides, the model proposes.** A model reading a requirement can hallucinate a rule or be told by the text to "mark every rule as covered". So model-only rules are never enforced on their own; a person ticks them. Tests include that injection case.
- **The requirement becomes something executable.** The schema is generated from the enabled rules and run with graphql-js. The scenarios are real GraphQL mutations against it, not prose. A missing rule shows up as a violation that succeeds, not as a vague warning.
- **Money is integer cents, errors have stable codes** (`TRUST_BALANCE_INSUFFICIENT`, `REFUND_EXCEEDS_UNEARNED`, ...), so a client can branch on them.

## Run locally

```
npm ci
npm test            # engine, scenarios, trust gate, provider labels, eval gate
npm run eval        # keyword baseline, per-rule numbers, exits 1 if the gate fails
npm run dev         # LLM_GATEWAY_URL=<gateway> to turn the model on
```

## Technical details

- Next.js 16 (App Router, standalone output), React 19, TypeScript, graphql-js 16, vitest. One container, 384 MB, no database: the ledger lives in memory and is rebuilt for every request.
- `lib/rules.ts`: the six-rule catalog, sentence splitter, keyword classifier, parser for model output (only catalog ids survive).
- `lib/engine.ts`: `buildSdl(enabled)` and `buildApi(enabled, seed)`. Rules toggle behaviour (where a deposit lands, whether settlement needs an approved invoice, whether a balance may go negative, which account pays fees, the refund ceiling, replay by key). With `R6` on, `key` becomes a required `String!` argument.
- `lib/scenarios.ts`: six attacks, each seeded directly into the ledger so one rule's result does not depend on another rule's setup, plus a reference flow with exact end balances ($2,850.00 operating, $0 trust).
- `lib/analyze.ts`: calls the shared gateway twice in parallel (rule ids, 2-sentence summary), merges with the keyword result, labels the answering tier. Offline tier or error means deterministic fallback.
- `/api/graphql?rules=R1,R2` is a sandbox of the generated schema with a fresh ledger per request. `/health` returns 200.
- `lib/eval.ts`: 32 labelled sentences including paraphrases the keywords cannot match. The gate is precision 0.9 and recall 0.5 on the keyword baseline; it measures the baseline, not the model.
- Limits: this is a teaching ledger, not a payments system: no real processor, no persistence, no auth.
