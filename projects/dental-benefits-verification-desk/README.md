# dental-benefits-verification-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://dental-benefits-verification-desk-demo.tanglement.dev

![verification desk](docs/screenshot.png)

A dental practice has to know what insurance will cover before the patient is treated. A wrong benefit breakdown becomes a denied claim weeks later. This desk verifies eligibility for an upcoming appointment, writes the breakdown into the practice management system only when every number traces to the payer's response, and hands everything else to a person with enough context to finish it.

All patients, payers and responses are invented. The clearinghouse and the practice management system are simulated; no real payer is called.

## Try it

1. Verify the clean appointment. The agent sends the inquiry, reads the response, checks the numbers and writes to the practice record.
2. Tick **Make the next draft wrong** and verify again. The guardrail sees values that do not match the response and stops the write.
3. Pick the payer outage. Retries run out, the item lands in the exception queue, and one click sends it again.
4. In the queue, confirm an item with a note on how it was checked, or replay the stored response to see whether a bad result came from our mapping or from the payer.

## How it keeps a wrong answer out of the practice

- The agent has a small set of tools. A model may choose to stop for a person; it can never write past a failed check.
- Free-text coverage clauses are read by rules and by a model. A model reading counts only when its quote is word for word in a payer message, and it can add a restriction but not remove one.
- No patient identifiers are sent to the model.
- Writes to the practice record are version-checked, so a newer edit is never overwritten.
- When the model is slow or unavailable the rules decide, and the trace says which one did.

## Technical details

- Node.js and TypeScript API (Express), React front end (Vite).
- PostgreSQL. The container starts its own small server unless `DATABASE_URL` points elsewhere (data resets on restart). Run outside the container without it, the app uses the embedded PGlite engine.
- X12 270/271 subset built and parsed in `src/x12.ts`; checks in `src/breakdown.ts`; agent loop in `src/agent.ts`.
- Queue: the verification table by default, Amazon SQS when `SQS_QUEUE_URL` is set, with `src/lambda.ts` as the worker.
- `infra/template.yaml` is an AWS SAM template (SQS, dead-letter queue, Lambda, alarm). It is provided as code and has not been deployed.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.

```
npm ci
npm run typecheck && npm run build && npm test
npm start
```
