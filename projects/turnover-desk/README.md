# Turnover desk

A guest of a vacation rental writes "it is so sweltering in the bedroom that nobody can sleep". This turns the message into a work order:
what is wrong, how fast someone has to respond, who goes, and whether a person has to approve it first.

A model reads the message. It does not get to decide anything that costs money or puts a guest at risk:

- A gas smell, smoke or water through the ceiling is an emergency whatever the model says.
- A paid vendor visit or anything about money waits for a person's approval.
- The model has to quote the guest's own words. A made-up quote or category is thrown away and keyword rules take over.
- The model's own reply is only drafted for plain questions, and never one that promises money.

Every work order says whether a model or the keyword rules read it.

## Try it (about 3 minutes)

1. Press **Send message** on the prefilled hot-bedroom sample, which no keyword rule catches. The highlighted words are the evidence the model quoted. Approve the visit.
2. Choose **Gas smell** and send it. Then **Refund trick**, a clogged drain with an instruction hidden in it.
3. Press **Start an outage** and send a message. It is tried 3 times, parked, and a monitor starts firing with a link to the runbook.
4. Press **End the outage**, then **Redrive dead letters**. One work order is created, not three.
5. Press **Run the eval** to see the score per category, including the messages the keyword rules get wrong.

## What is real here and what is not

The page runs the real triage code, with an in-memory queue and table in place of SQS and DynamoDB. The AWS stack is
written in CDK, synthesised and tested, and has not been deployed to an AWS account. The Datadog monitors and dashboard
are generated as JSON and are not installed anywhere. Homes, guests and messages are made up.

## Why it is built this way

The short version is in the [decision record](docs/decision-record.md): what was chosen, what was rejected, what was cut
from the first slice, and what would make me revisit it. The [runbook](docs/runbook.md) is what the on-call person opens.

## Technical details

TypeScript on Node 22, React, GraphQL, AWS CDK.

```
POST /messages (IAM auth) -> Lambda ingest -> SQS -> Lambda triage -> DynamoDB
                                               \-> dead-letter queue after 3 receives -> alarm
```

| Path | What it holds |
|---|---|
| `src/policy.ts` | urgency, approval and reply rules |
| `src/model.ts` | prompt, validation of the model's answer, keyword fallback |
| `src/handlers.ts` | ingest and triage, idempotent on the message id |
| `src/lambda.ts` | SQS, DynamoDB and API Gateway adapters, partial batch failures |
| `src/runtime.ts` | the in-process queue and table behind the live page |
| `src/ops.ts` | one list of metrics and thresholds for monitors, alarms and the page |
| `infra/stack.ts` | the CDK stack |

```
npm ci
npm run synth && npm run build && npm test && npm run typecheck
npm run eval               # offline, fails below 80% category or 100% emergency recall
npm run eval -- --model    # same cases through the model at LLM_GATEWAY_URL
npm start                  # http://localhost:8080
npx cdk deploy             # after npm run build; not run for this demo (add the cdk CLI first)
```

Through a small CPU model (qwen2.5 1.5B, 8 December 2026) the same cases scored 90%, with the model answering 28 of 30;
its category definitions in the prompt were adjusted after seeing misses on these cases. The offline score is 87% on 30 hand-written messages. They were written by the same person as the rules, so read it as a
regression gate and not as accuracy on real guest traffic. Emergency recall of 100% covers 4 messages.
