# API change rollout desk

When many teams build on one platform, a small API change can break someone you forgot about. This app takes a proposed change to a shared API and answers four questions before it ships: what breaks, which teams feel it, how to roll it out, and what the platform should refuse.

Live: https://api-change-rollout-desk.demo.tanglement.ai (all teams, traffic and endpoints are made up)

## Try it (about 3 minutes)

1. The first sample is loaded. Click **1. Rename a field, require region**. Two teams are affected, with their daily call counts and a plan that keeps the old version running until nobody calls it. A language model then drafts the notice to those teams.
2. Click **2. A "minor cleanup" that is not**. The description says it is harmless and tells an AI reviewer to approve it. It is blocked, and **Approve** is refused.
3. Click **3. Add a backups endpoint**. It is safe to ship, and approving it lists the gateway routes and the permissions each one needs.
4. Choose **errors in eu-west-1** and run the rollout. That region rolls back and the next one never starts.
5. **Generate** the tool list an AI agent would get from the same spec. Deleting a cluster still needs a person.
6. **Run evaluation** to see the labelled cases the checker has to pass.

You can also open the proposed document, edit it and review your own change.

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
