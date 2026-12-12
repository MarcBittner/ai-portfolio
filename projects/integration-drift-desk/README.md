# Integration drift desk

A native customer-facing integration breaks the day the partner CRM renames a field. This app takes a proposed change to a partner API (TypeScript on Node, no dependencies) and answers, before any customer notices: which customer integrations break on schema drift, how to roll the fix out, and what the factory must refuse.

Live: https://integration-drift-desk.demo.tanglement.ai (all customers, traffic and endpoints are made up)

## Why this fits an integration-factory engineering lead

- Schema drift is caught by a diff engine run against each customer's per-customer field mapping (Salesforce sync, HubSpot sync, enrichment worker, support widget), so the report names the integrations that read the old field.
- Required input, narrowed enums, removed operations, scope changes and type changes are classified as ship, migrate-first or blocked.
- Rate limits, idempotency keys, scopes and sunset dates are required on changed operations.
- Rollout is a per-environment canary that rolls back when the error budget burns.
- A disguised "minor cleanup" with a prompt-injection line is blocked and cannot be approved.
- Destructive tools generated for an AI agent need a person.

## Try it (about 3 minutes)

1. Click **1. Rename a field, require owner**: two integrations are affected, with daily call counts and a plan.
2. Click **2. A "minor cleanup" that is not**: it is blocked and **Approve** is refused.
3. Click **3. Add a notes endpoint**: safe to ship.
4. Pick an environment with errors and run the rollout: it rolls back and later stages never start.
5. **Run evaluation** to see the labelled cases the checker has to pass.

## Why it is built this way

- **Code decides, the model writes.** Whether a change is breaking is a question with a right answer, so a diff engine answers it. The model only turns the result into a message people will read.
- **The model is checked.** A draft that states a number or team the code did not compute, drops an affected team, calls a breaking change safe or stops mid-sentence is replaced by a template, and the page shows why.
- **Impact is measured in callers, not lines.** A change nobody uses should not wait; a one-word rename that a busy team reads should.
- **Standards apply to what you touch.** Auth, permissions, rate limits, idempotency and sunset dates are required on changed operations, so old debt does not stall new work.

## Limits

The check on the model covers teams, numbers, safety claims and cut-off text, not which endpoint it ties to which team; the findings table is the source of truth. The diff covers a practical subset of OpenAPI 3 (JSON bodies, local references, no `oneOf`/`allOf`). Publishing, the rollout and its error rates are simulated. The audit trail lives in memory. The model is a small free one on a CPU, so a new draft can take a minute or two, and when it is busy you get the template.

## Technical details

TypeScript on Node 22, run directly (type stripping), no runtime dependencies. One container, 128 MB.

| File | Job |
|---|---|
| `src/diff.ts` | Breaking changes and gateway standards |
| `src/review.ts` | Consumer impact, verdict, rollout plan, planted-instruction check |
| `src/notice.ts` | Facts given to the model and the check on its answer |
| `src/rollout.ts` | Region-by-region canary on SLO burn rate |
| `src/agent-tools.ts` | MCP-style tool definitions from the spec |
| `src/eval.ts`, `src/eval-cases.ts` | Per-class evaluation and gate |

```bash
npm ci
npm run typecheck && npm test && npm run eval
PORT=8000 npm start
```

`LLM_GATEWAY_URL` points at any OpenAI-compatible `/v1/chat/completions`. Without it the app runs fully, using the template notice. The evaluation is a regression gate over hand-labelled cases, not a measure of accuracy on real specs. The author's free-text description is never sent to the model.
