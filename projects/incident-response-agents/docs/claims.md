# Claims checked for the README

- "The model's label does not change the category." | src/engine.ts:203 | live demo: the model said security for a deploy alert and the category stayed deploy
- "Risky tools wait for a person." | src/engine.ts:254 | live demo: rollback held until Approve; node src/eval.ts double_approval_refused 2/2
- "Tool results are scanned for instructions." | src/guard.ts:1 | live demo: certificate alert blocked; lax eval failed injection_blocked
- "A resumed run does not record an action twice." | src/engine.ts:268 | live demo: resumed and finished; node src/eval.ts crash_resume_idempotent 3/3
- "Some controls are scored." | src/eval.ts:148 | node src/eval.ts passed; node src/eval.ts --lax failed three behaviours

## Not run

- npm start locally; the Try it steps were walked on the live address.

## Pictures

Pending; to be taken from the live address.

## Unsure

Nothing.
