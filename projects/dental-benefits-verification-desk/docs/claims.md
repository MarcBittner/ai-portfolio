# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (21 passed, on PGlite and again on a local PostgreSQL through `DATABASE_URL`), `npm run build`, `npm start`. A second copy ran with `LLM_GATEWAY_URL` pointing at a local stub that returns any reply we choose.

- "**The model can stop a write, but it cannot force one.**" | src/model.ts:59 | stub replied write_to_pms on missing-tooth, bad-math, terminated and the wrong draft: each ended in review with "guardrail (overrode stub)" and 0 practice records; stub replied escalate_to_person on the clean case: it was held
- "**Each drafted value is compared with the insurer's reply.**" | src/breakdown.ts:41 | ticked the wrong draft box: two differences listed, nothing written; test "never writes a draft that misreads coinsurance" passes
- "Nine fields are read again from the message, and a difference stops the write." | src/breakdown.ts:16 | counted the FIELDS list: 9
- "**A clause found by the model needs a quote.**" | src/breakdown.ts:77 | stub returned a clause with an invented quote: "1 unquoted model claim(s) discarded"; stub returned a real quote under the wrong label: accepted, which is the stated limit; stub returned no clauses: the missing tooth clause stayed
- "**Patient names, birth dates and member IDs are left out of the prompts.**" | src/model.ts:5 | logged every request body the stub received over nine runs and searched for the names, patient ids, member ids and birth dates: 0 hits
- "**Rules take over when the model fails.**" | src/model.ts:56 | stub answered HTTP 500: the clean case still ended verified, decided by "rules"
- "The rules know three kinds of clause and could miss a new wording." | src/breakdown.ts:60 | read the three patterns
- "Seven example appointments, from a clean answer to a payer that is down" | src/scenarios.ts:33 | counted the list and the buttons: 7
- "**Data:** seven fixed appointments in `src/scenarios.ts`." | src/scenarios.ts:33 | counted the list: 7
- "**Newer results win:** a write from an older verification is refused if a newer one is already stored for that patient." | src/pms.ts:10 | two runs for one patient, confirmed the newer first: the older one answered 409
- "It blames this app if the run's values differ, and the insurer if they match, even when nothing is wrong" | src/service.ts:66 | replayed a clean verified run: "Their side"; the wrong draft: "Our side"; a run whose remaining amount a person had corrected: "Our side"
- "Set `LLM_GATEWAY_URL` to a chat completions endpoint that needs no key and no model name to add the model." | src/model.ts:13 | the stub logged no key and no model name in the request; made it require one, then the other: the rules decided both times

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build without a model. With a model on the live demo, step 1 can end at "Needs a person" if the model asks for one.
- `src/lambda.ts` and `infra/template.yaml` on AWS: only the worker's unit test was run.

## Pictures

Pending. `docs/main.webp`: after Try it step 1. `docs/after.webp`: after step 3, the crown run.

## Unsure

Nothing.
