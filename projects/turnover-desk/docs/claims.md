# Claims

- "**Listed hazard words make an emergency whatever the model says.**" | src/policy.ts:4 | local run: Gas smell gave emergency; npm test
- "**Billing, plumbing, climate and appliance work orders wait for a person.**" | src/policy.ts:47 | local run: Refund trick awaited approval
- "**The model has to quote the guest.**" | src/model.ts:44 | npm test
- "**A model reply is used only for plain questions.**" | src/policy.ts:52 | npm test
- "**A message that is already handled gets no second work order.**" | src/handlers.ts:26 | local run: redrive made one work order; npm test
- "Scores the keyword rules on 30 labelled messages" | src/cases.ts:1 | npm run eval: 87%, emergency recall 100%
- "The message is tried 3 times and parked, and a monitor fires." | src/runtime.ts:1 | local run: three attempts, then dead letter

- "**Eval:** `npm run eval` fails below 80% category accuracy or full emergency recall." | src/eval.ts:7 | npm run eval passed at 87%

## Not run

No live address is running. The model path was not run; the CDK stack was synthesised, not deployed.

## Pictures

Pending.
