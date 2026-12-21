# Subrogation recovery workbench

When an insurer pays a claim that someone else caused, it can ask the at-fault party's insurer to pay it back. That is subrogation. This workbench shows how a small engineering team can find the paid claims worth chasing, explain why, draft the demand with AI that is checked against the case file, and process the "claim paid" events behind it with queues and serverless functions.

**Live demo:** https://subrogation-recovery-workbench.demo.tanglement.ai

## Try it (about 3 minutes)

1. **Cases tab.** Seven invented paid claims are ranked by priority: expected recovery, evidence strength and how close the limitation date is. Two are not recoverable (hail with no third party; the insured was 70% at fault) and say why.
2. **Run a different query.** Press *Texas or California*, or edit the filter document. It is a MongoDB-style filter (`$or`, `$gte`, `$in`, dotted paths); a bad operator returns a clear error.
3. **Open C-1001.** The limitation date is weeks away and it is flagged. Press *Draft demand letter with AI*. The letter names the model tier that answered. Below it, a check confirms every dollar amount matches the case file; a draft with an invented figure is replaced by the fixed template and the page says so.
4. **Open C-1006.** The draft button is disabled: no responsible third party.
5. **Event pipeline tab.** Send a valid event: it passes through the screen queue and the letter queue and a demand document lands in object storage. Send the malformed event: it is received three times, fails each time and ends in the dead-letter queue with the reason.

## Why it is built this way

| Choice | Why | What it costs |
|---|---|---|
| React and TypeScript front end, Node API | One language end to end, so one engineer can follow a feature from screen to queue | Express is simple; a real service adds auth and validation middleware |
| Documents queried with MongoDB filter syntax | Case data is document-shaped (evidence list varies by case) and the same filters work against a real collection | The demo runs a small in-memory evaluator, not a MongoDB server |
| Event pipeline written as plain Lambda-shaped handlers | The same `screenHandler` and `letterHandler` run in the demo and under `serverless/template.yaml` | The demo queue is a simulation: no visibility timeouts or batching |
| AI draft is checked, not trusted | A wrong dollar amount in a demand letter is a business error, so every figure must match the file | The check is strict and rejects some acceptable wording |
| Least-privilege IAM, dead-letter queues in the template | Failed events are kept for a person to look at instead of retried forever | The template is tested for shape, not deployed from this repo |

## Technical details

- `src/subro.ts` recovery rules: expected recovery = (paid + deductible) x other party's fault share, capped by their policy limit; limitation date by state; arbitration forum when both carriers are signatories and the amount is $100,000 or less; priority = expected x evidence score x urgency. Dates and limits are invented sample values, not legal advice.
- `src/store.ts` MongoDB-style filter evaluator. `src/pipeline.ts` handlers plus an in-memory SQS/S3 simulation with a 3-receive dead-letter rule. `src/letter.ts` prompt, figure check and fallback; calls the shared model gateway named by `LLM_GATEWAY_URL`.
- `serverless/template.yaml` AWS SAM: HTTP API, three Lambda functions, two SQS queues with a dead-letter queue, an encrypted private S3 bucket, per-function IAM policies scoped to one queue or one key prefix.
- `npm run typecheck`, `npm test` (node test runner), `npm run build`, `npm start` (PORT, default 8080). Cases reset when the server restarts.
