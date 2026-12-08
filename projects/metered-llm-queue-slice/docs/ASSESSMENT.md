# Architecture assessment of this slice (one page)

## What it is
API Gateway (JWT) -> API Lambda -> SQS (+ dead-letter queue) -> worker Lambda -> Bedrock; job state in DynamoDB.
The model call sits behind a queue because it is the slowest, least reliable and only per-use-priced step.

## Keep
- Queue between request and model: traffic spikes become queue depth, not timeouts or a spend spike.
- Worker reserved concurrency: the ceiling on model spend per second is one number.
- Worker role may invoke only the listed models. No model-chosen tool runs without a person approving it.
- Retrieval returning nothing means no model call.

## Risks, in priority order
1. **No per-user quota or budget in the AWS path.** The local service enforces both; the Lambda path has only the
   API throttle. Add an atomic DynamoDB counter in the API Lambda before launch.
2. **No read route.** The module accepts and processes jobs; a GET route scoped to the token subject (or push
   over WebSocket) is still needed.
3. **At-least-once delivery can bill twice.** Add a conditional write that claims the job before the model call.
4. **One provider, one attempt in the Lambda path.** The retry-then-second-model chain exists locally only; port it.
5. **Pattern filter is a first layer.** It will miss paraphrases. Keep the tool allowlist and citation check, and add
   Bedrock Guardrails or a classifier once real traffic shows what gets through.
6. **Eval set is tiny and hand-written.** Grow it from reviewed production requests; add a judged answer-quality set
   before any model swap.

## Defer
VPC, vector database, container orchestration, multi-region. None changes an outcome at this size; each adds
operating work for a small team. Revisit retrieval when the library no longer fits a keyword index.

## Phased plan
| Phase | Scope | Done when |
|---|---|---|
| 1 | Risks 1 to 3, deploy dev and staging from one pipeline | load test holds the target rate with an empty dead-letter queue |
| 2 | Provider fallback, tracing, spend dashboard, restore drill | one provider outage rehearsed; table restored from point-in-time recovery |
| 3 | Judged evals gate model changes; guardrail layer | a model swap is accepted or refused by numbers |

## Not verified
The Terraform passes `terraform validate`; it has not been applied to an AWS account, and no load test has run.
Prices in the router table are illustrative, not a quote.
