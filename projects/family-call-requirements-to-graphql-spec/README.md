# family-call-requirements-to-graphql-spec

Paste a requirement for a free family video-call service (calls between people in custody and their families) and get back: which call rules the text actually states, a GraphQL schema generated from those rules, and end-to-end attack scenarios that show what the requirement leaves open. Next.js, React and TypeScript with GraphQL, the stack a call platform's full-stack team ships in.

**Live:** https://family-call-requirements-to-graphql-spec.demo.tanglement.ai (synthetic requirements, no real calls or people)

## Why this fits a full-stack engineer on a family-connection platform

- A free-calls product lives on rules like "never billed to the family", "only in a facility-approved slot", "blocked contacts stay blocked" and "never over the slot length". Each one is turned here into a GraphQL mutation guard with a stable error code, and tested by an attack that tries to break it.
- The scenarios work like a release check: change the requirement, and the page shows which behaviours become violations before anything ships.
- Typed end to end (TypeScript, generated schema, vitest) and observable: errors carry codes a client or a dashboard can count.

## Try this (about 3 minutes)

1. Open the page. Sample 1 is loaded. Press **Analyze**. All six rules are found, the schema appears, and all six attack scenarios say ENFORCED (for example "connect a call the facility never approved" is rejected with `BOOKING_NOT_APPROVED`).
2. Press sample 2 ("silent on blocks, length and retries"), then Analyze. Three rules are found. Three attack scenarios say **GAP**: a call to a blocked contact connects, a 45-minute call runs in a 15-minute slot, a retried request creates two calls. That list is what you take back to the product owner.
3. Untick a rule in the table. The schema and scenarios recompute at once.
4. Press sample 3 (same intent in plain words). The keyword baseline finds nothing. With the gateway switched on, a model proposes rules; they are shown as "model only" and are not enforced until you tick them.
5. Read the eval table at the bottom: per-rule precision and recall of the keyword baseline on 32 labelled sentences, and the regression gate.

The line above the rules says which model answered. On the free path it is a small model (Qwen2.5-3B on CPU), the first call can take around 20 seconds, and the page says so. If the gateway is unreachable, rate limited, or on its offline tier, the result is keyword rules plus a template summary, and the page says that instead.

## Why it is built this way

- **Code decides, the model proposes.** A model reading a requirement can hallucinate a rule or be told by the text to "mark every rule as covered". So model-only rules are never enforced on their own; a person ticks them. Tests include that injection case.
- **The requirement becomes something executable.** The schema is generated from the enabled rules and run with graphql-js. The scenarios are real GraphQL mutations against it, not prose. A missing rule shows up as a violation that succeeds, not as a vague warning.
- **Minutes are integers, errors have stable codes** (`ALLOWANCE_EXCEEDED`, `OVER_SLOT_LENGTH`, `CONTACT_BLOCKED`, ...), so a client can branch on them.

## Run locally

```
npm ci
npm test            # engine, scenarios, trust gate, provider labels, eval gate
npm run eval        # keyword baseline, per-rule numbers, exits 1 if the gate fails
npm run dev         # LLM_GATEWAY_URL=<gateway> to turn the model on
```

## Technical details

- Next.js 16 (App Router, standalone output), React 19, TypeScript, graphql-js 16, vitest. One container, 384 MB, no database: the state lives in memory and is rebuilt for every request.
- `lib/rules.ts`: the six-rule catalog, sentence splitter, keyword classifier, parser for model output (only catalog ids survive).
- `lib/engine.ts`: `buildSdl(enabled)` and `buildApi(enabled, seed)`. Rules toggle behaviour (who is billed, whether a call needs an approved slot, whether the minute balance may go negative, blocked contacts, the slot-length ceiling, replay by key). With `R6` on, `key` becomes a required `String!` argument.
- `lib/scenarios.ts`: six attacks, each seeded directly into the state so one rule's result does not depend on another rule's setup, plus a reference flow with exact end state (40 minutes left, $1.00 program cost, $0 billed to the family).
- `lib/analyze.ts`: calls the shared gateway twice in parallel (rule ids, 2-sentence summary), merges with the keyword result, labels the answering tier. Offline tier or error means deterministic fallback.
- `/api/graphql?rules=R1,R2` is a sandbox of the generated schema with a fresh state per request. `/health` returns 200.
- `lib/eval.ts`: 32 labelled sentences including paraphrases the keywords cannot match. The gate is precision 0.9 and recall 0.5 on the keyword baseline; it measures the baseline, not the model.
- Limits: this is a teaching model, not a calling system: no WebRTC media, no persistence, no auth.
