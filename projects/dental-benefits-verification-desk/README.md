# dental-benefits-verification-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://dental-benefits-verification-desk-demo.tanglement.dev

![a crown appointment held for a person because of clauses in the payer notes](docs/screenshot.png)

A dental practice has to know what insurance will cover before the patient is treated. A wrong answer becomes a denied claim weeks later. This desk checks an upcoming appointment with the insurer, writes the result into the practice's records only when every number matches the insurer's reply, and hands everything else to a person. All patients, insurers and replies are invented, and no real insurer is called.

## Try it

Press **Reset demo data** first: the demo is shared.

1. Press **Cleaning, plan answers cleanly**. The run shows each step and ends **Verified**, and the values appear under **3. Practice management system**.
2. Tick **Make the next draft wrong**, then press **Cleaning, plan answers cleanly** again. The check finds values that differ from the insurer's reply and nothing is written.
3. Press **Crown with a clause in free text**. It stops at **Needs a person** because of two clauses in the insurer's notes.
4. On that item, type a note in **How was this confirmed?** and press **Confirm and write to practice system**. Then press **Replay the 271: our bug or theirs?** to see which side a bad value came from.
5. Press **Payer is down**. After three attempts the work goes to a person, with a **Send the 270 again** button.

## Why it is built this way

- The agent has a small set of tools. A model may choose to stop for a person, but nothing can write past a failed check.
- Notes in free text are read by rules and by a model. A model reading counts only when its quote appears word for word in the insurer's message, and it can add a restriction but not remove one.
- No patient identifiers are sent to the model.
- Writes to the practice record are version checked, so a newer edit is never overwritten.
- When the model is slow or unavailable the rules decide, and the trace says which one did.

## Technical details

- Node.js and TypeScript API (Express), React front end (Vite).
- PostgreSQL. The container starts its own server unless `DATABASE_URL` is set, and data resets on restart.
- A subset of the X12 270/271 insurance messages is built and parsed in `src/x12.ts`. Checks are in `src/breakdown.ts` and the agent loop in `src/agent.ts`.
- The work queue is a database table, or Amazon SQS when `SQS_QUEUE_URL` is set, with `src/lambda.ts` as the worker. `infra/template.yaml` describes that setup and has not been deployed.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- Tests cover the checks, retries and hand-off, single processing of a queue message, stale writes, the message format and the API.
- Not included: a real clearinghouse or practice system, and sign-in.

```sh
docker build -t dental-benefits-verification-desk . && docker run -p 8080:8080 dental-benefits-verification-desk
```
